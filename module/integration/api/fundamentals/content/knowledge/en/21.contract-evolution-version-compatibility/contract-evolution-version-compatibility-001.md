# Distinguishing Syntactic, Semantic, and Behavioral Compatibility

An orders API currently returns:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_2048",
  "totalAmount": 250000,
  "currency": "VND",
  "status": "confirmed"
}
```

In the new version, the JSON still has the same fields and data types as before. However, the implementation team changes how `totalAmount` is interpreted from **the payable amount** to **the pre-discount amount**, or automatically changes the `confirmed` status to `paid` right after order creation. The old client still parses the JSON successfully and reports no schema errors, yet the invoice displays the wrong amount or the payment flow is triggered by mistake. **This is a semantic or behavioral compatibility failure even though the syntax has not changed.**

Conversely, the API adds a `"displayLabel"` field to the response. This change looks completely harmless, but a client whose JSON decoder is configured to reject unknown fields can suddenly stop working. **Even an additive change is not necessarily syntactically compatible with every consumer.**

To design an API as a **communication contract between systems**, it is necessary to distinguish three layers of compatibility:

1. **Syntactic compatibility:** do the data, requests, and responses still conform to the **format and structure** that both sides can read/validate?
2. **Semantic compatibility:** do the fields, values, events, conditions, and business rules still **carry the same meaning** that the consumer relied upon?
3. **Behavioral compatibility:** does the same sequence of interactions still lead to the **outcomes, side effects, errors, timing, and operational properties** that the consumer was promised?

This lesson is part of the chapter **Contract Evolution, Versioning, and Compatibility** in the `INTEGRATION_API_FUNDAMENTALS` module. The module builds the foundation of API design from request-response, data exchange, and HTTP to errors, versioning, security, reliability, and performance. Therefore, compatibility here does not stop at OpenAPI or JSON Schema, but encompasses **the entire contract that clients can observe and depend on**.

The URIs, versions, amounts, rules, and services below are learning examples. Deciding whether a change is compatible in a real system must be based on the **published contract, actual consumers, and supported usage scenarios**.

After this lesson, you will be able to:

- Classify changes across the three layers of **syntax – semantics – behavior**, not just by schema diff.
- Evaluate the direction of compatibility between a **new server and an old client**, or a new client and an old server.
- Identify hidden breaking changes in currency units, enum meanings, defaults, nulls, HTTP errors, pagination, idempotency, and authorization.
- Design tests and rollout processes that let the API evolve while still protecting existing integrations.
- Decide when to extend within the same version and when a transition phase or a new version is needed.

## 1. Compatibility is a relationship between two systems, not a label on a file

An OpenAPI specification can be valid, a response can be well-formed JSON, and a server unit test suite can pass, yet an old client still breaks when running against the new server. The reason: **"valid" is different from "compatible"**.

Let us separate three questions:

| Question | Preliminary check | Failure example |
|---|---|---|
| **Syntax** — can it be read? | JSON parser, OpenAPI/JSON Schema, decoder, type validator | `totalAmount` changes from number to object |
| **Semantics** — is it understood correctly? | Field definitions, units, invariants, business examples | `totalAmount` is still a number, but changes from payable total to pre-discount total |
| **Behavior** — can it be used as before? | Integration/contract tests across HTTP sequences and side effects | POST previously returned 201 when creation finished, now returns 202 while the client assumes creation is already done |

**The three layers should not be treated as completely separate.** One change can break multiple layers. Converting `totalAmount` to a string is syntactic, but if it simultaneously changes the unit, it is also semantic. Changing a response from 201 to 202 is HTTP behavior and may come with schema changes.

### Example where looking only at the schema misses the issue

```json
{"totalAmount":250000,"currency":"VND"}
```

Both versions parse validly against:

```json
{
  "type":"object",
  "required":["totalAmount","currency"],
  "properties":{
    "totalAmount":{"type":"integer"},
    "currency":{"type":"string"}
  }
}
```

However, in v1, `totalAmount` is the **final amount to be collected**; in v2, it is the **list price before discount**. The schema cannot automatically detect this change in meaning.

## 2. A three-ring contract verification model

```mermaid
flowchart TD
  A["API changes"] --> B{"Can syntax still be read<br/>and validated properly?"}
  B -->|No| C["Structural/format breaking change"]
  B -->|Yes| D{"Are field, enum, unit,<br/>and invariant meanings preserved?"}
  D -->|No| E["Semantic breaking change"]
  D -->|Yes| F{"Are interaction sequence, errors,<br/>side effects, and timing preserved?"}
  F -->|No| G["Behavioral breaking change"]
  F -->|Yes| H["Compatibility candidate"]
  H --> I["Verify with real consumers,<br/>contract tests, and rollout"]
```

The diagram helps remember the order of analysis, **not an algorithm that proves absolute compatibility**. A change is assessed as safe when it aligns with the **supported set of consumers, data, and behaviors** within a defined scope.

### Three questions for every review

- Can the old client **receive and decode** the new message without error?
- Once decoded successfully, does the old client **interpret the data correctly** for its business purpose?
- When the old client calls the API in the **previous sequence**, does it still achieve the same result and have errors handled in the published way?

If you only answer the first question, two major layers of risk remain.

## 3. Distinguishing compatibility directions: who is new, who is old?

The terms *backward compatibility* and *forward compatibility* easily spark debate if you do not specify **which side is evolving**.

In client–server APIs, concrete scenarios should be stated:

| Interaction pair | Practical question | Common name from the provider's perspective |
|---|---|---|
| **Old client → New server** | Will deploying the new API break existing apps? | Backward compatibility of the new API |
| **New client → Old server** | Can a client deployed first continue running against an old API instance? | Forward compatibility, or rollout compatibility |
| **Old consumer ← New event** | Can a consumer read messages from a new producer? | Forward compatibility of the **old reader** with new data |
| **New consumer ← Old event** | Can a new consumer read historical old messages? | Backward compatibility of the **new reader** with old data |

In a schema registry, labels such as *backward*, *forward*, and *full* may be defined from the perspective of **reader/writer schemas** and differ from how people talk about public APIs. **Do not just write "backward compatible: yes"**; state explicitly *the sender version, receiver version, message type, and tests run*.

### Two-version matrix

```text
                  Server v1       Server v2
Client v1       baseline        must continue working
Client v2       depends on rollout     final target
```

If servers roll out cluster by cluster, a client may hit both v1 and v2 during the same period. If old clients live on mobile devices for months, the server must support client v1 longer. **The deployment cycle of each side is an architectural constraint**, not merely a matter of putting `/v2` in the URL.

## 4. Request and response directions are asymmetric

An API provider both **receives requests** and **emits responses**:

- For **requests**, the new server needs to continue **accepting valid requests from old clients**.
- For **responses**, the new server needs to continue **returning representations that old clients understand and use correctly**.

The two sides carry different risks.

| Change | Request sent by client | Response sent by server |
|---|---|---|
| Add an **optional** field | Old clients do not send it, so it is usually still accepted | Old clients may reject unknown fields |
| Add a **required** field | Old clients do not send it → breaking | Old consumers may read it, though the new schema and semantics must be checked |
| Remove a field | Old clients still sending the field may be rejected or ignored differently than before | Old clients reading that field will fail |
| Change type | Old clients sending the old format may be rejected | Old client decoders/logic may break |
| Relax input validation | Usually allows more requests | May alter business outcomes |
| Tighten input validation | Previously valid old requests may be rejected | Not applicable to response schema |

**"Adding a field is non-breaking" is only a conditional rule of thumb**, not an absolute truth. Reader tolerance, data meaning, and the contract can make a small change breaking.

## 5. What does syntactic compatibility include?

Syntax in API integration covers much more than whether a string is valid JSON:

- **Media type:** `application/json`, `application/problem+json`, binary, XML.
- **Structure:** object/array, field names, nesting, required/optional fields.
- **Types:** string, integer, number, boolean, null, array, object.
- **Schema constraints:** enum, min/max, pattern, minItems, uniqueItems, additionalProperties.
- **Encoding:** UTF-8, base64, protocol-level compression/transport.
- **Field/header/query parameter/path parameter names** and how they are parsed.
- **OpenAPI/JSON Schema structure** used by code generators and strict deserializers.
- **Error format:** Problem Details body or custom error schema.

A change from:

```json
{"price":250000}
```

to:

```json
{"price":{"amount":250000,"currency":"VND"}}
```

changes `price` from a number to an object. A client expecting an integer will fail to parse, map the wrong type, or perform invalid calculations: **syntactically incompatible**.

### "Seemingly simple" data conversions are still dangerous

```json
{"orderId":2048}
```

into:

```json
{"orderId":"2048"}
```

Although JavaScript may coerce types, Java/Kotlin/Go clients, validators, or generated SDKs may require a fixed type. IDs can also contain leading zeros or non-numeric characters later on. **Do not rely on implicit type coercion to claim compatibility.**

## 6. New fields in responses: safe when consumers tolerate extensions

Initial version:

```json
{
  "id":"ord_2048",
  "status":"confirmed"
}
```

New version:

```json
{
  "id":"ord_2048",
  "status":"confirmed",
  "displayLabel":"Order 2048"
}
```

If a consumer parses into an object that allows unknown fields and only uses `id`/`status`, adding `displayLabel` usually does not break it.

However, a strict JSON decoder may reject it:

```typescript
// Strict validator pseudocode: unknown fields can cause errors.
const OrderV1 = object({
  id: string(),
  status: enumOf("draft", "confirmed")
}).strict();

OrderV1.parse(responseV2); // May fail because of displayLabel.
```

**Conditions for calling this compatible:**

1. The contract states that consumers should **ignore unknown fields** when appropriate.
2. Parsers and SDKs are actually tested.
3. The new field does not change the meaning of old fields.
4. No sensitive data is inadvertently exposed in the response.
5. It does not push payload size past limits or cause significant operational impact.
6. Response caching/ETag and field-level authorization remain correct.

Even when syntactically compatible, a client with logic such as "if `displayLabel` is present, do not show status" can change behavior; you need to understand your consumers.

## 7. Adding a required field in a request is usually breaking

Suppose the old endpoint is:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"cartId":"cart_71"}
```

The new server requires adding `deliveryWindow`:

```json
{
  "cartId":"cart_71",
  "deliveryWindow":"morning"
}
```

If the server rejects old requests missing this field, **old clients' contracts are broken**, even if the response schema has not changed.

### A lower-risk transition approach

- Phase 1: add `deliveryWindow` as **optional** with a published default.
- Phase 2: have new clients send the field and record telemetry on the omission rate.
- Phase 3: update SDKs/documentation and announce the end-of-support date.
- Phase 4: make it required only after migration or in a **new API version** per policy.

If the new default changes the **delivery time** compared to old behavior, it can still be **semantically/behaviorally** breaking even though the server accepts the old syntax. Defaults must be evaluated as part of the contract, not merely as a workaround for the validator.

## 8. Null, missing, and default values: three meanings that should not be conflated

For example:

```json
{}
```

```json
{"nickname":null}
```

```json
{"nickname":""}
```

The three requests can carry different meanings:

- **Missing:** no change requested yet, or use default.
- **Null:** actively clear the value, or no data yet, depending on the contract.
- **Empty string:** a valid empty value, or invalid.

If the new version starts serializing missing fields as `null`, many clients may change behavior:

```typescript
// Pseudocode: old client relies on field absence.
if ("nickname" in profile) {
  renderNickname(profile.nickname.toUpperCase());
}
```

Previously, when the field was absent, the branch did not run; now `null` causes a runtime error. This can be both a **syntactic/schema change** (nullable) and a **semantic change** (missing vs null).

### PATCH APIs are especially sensitive

In JSON Merge Patch, `null` usually means **removing a member**. If the server changes `null` to "no change", the request still parses validly, but the update behavior is completely different. In JSON Patch, `add`/`remove`/`replace` operations have their own semantics; you must not change how paths/array indices are interpreted without evaluating compatibility.

**Document clearly:** which fields are optional, nullable, have defaults, how "omitted" differs from "explicit null", and the behavior per method.

## 9. Enums: a small change on the wire, a large risk in code

Response v1:

```json
{"status":"confirmed"}
```

Response v2 adds:

```json
{"status":"on_hold"}
```

It is still a JSON string, yet a client might use:

```typescript
function nextAction(status: "draft" | "confirmed" | "shipped") {
  switch (status) {
    case "draft": return "Edit";
    case "confirmed": return "Cancel";
    case "shipped": return "Track";
  }
}
```

Upon receiving `on_hold`, the function returns nothing. With a strict schema, `on_hold` may even be rejected at decode time.

### There are two aspects

- **Syntax/schema:** does the old enum set accept the new value?
- **Semantics/behavior:** what does the new value mean, which actions are valid, and does it affect UI/workflows?

If an enum is published as **closed**, adding a value can be breaking. If it is published as **extensible** and consumers must have an `UNKNOWN`/default branch, adding values can be safer; however, all sensitive business operations still need to be tested.

**Do not** map every unknown status to `confirmed` just to "keep running", especially in payments, shipping, or authorization. A safe fallback may be displaying "updating" and blocking dangerous actions until the real status is known.

## 10. Numbers, units, and precision: valid syntax does not guarantee the right meaning

```json
{"amount":250000,"currency":"VND"}
```

An integer does not tell whether `amount` uses:

- The major currency unit (VND).
- The smallest unit of the currency.
- Pre-tax or post-tax amount.
- Gross or net amount.
- Amount already collected or still payable.

If the server changes `amount` from post-discount amount to pre-discount amount while keeping type integer, an old client can **collect the wrong amount of money** even though both parser and schema pass.

### Tighter design

```json
{
  "price": {
    "amountMinor": 250000,
    "currency": "VND",
    "includesTax": true,
    "calculationBasis": "final_payable"
  }
}
```

Depending on the domain, clearer metadata helps reduce misunderstandings. However, **merely adding fields cannot fix silently changing the meaning of an old field**. If you must change units, you should create a new field/version or migrate with a support window.

### Number type and floating point

Changing from an integer to a floating-point JSON number may still parse as `number` in some languages, but cause **precision loss**, overflow, or different rounding. For money, you must choose an integer/decimal string convention, scale/precision, and rounding policy rather than assuming "JSON number is enough".

## 11. Time and timezones: same string, different instant

Response v1:

```json
{"createdAt":"2026-11-27T08:10:04Z"}
```

Response v2:

```json
{"createdAt":"2026-11-27T08:10:04"}
```

Both are strings, but the second string lacks an offset, making it hard for consumers to determine the absolute instant. Even if the RFC 3339 format is kept, changing `createdAt` from **the time the order was written to the DB** to **the time the user clicked the button** still changes the semantics.

Points to document in the contract:

- Which milestone do `occurredAt`, `createdAt`, `processedAt`, and `updatedAt` measure?
- Which timezone? UTC or an explicit offset?
- Is millisecond/microsecond precision guaranteed?
- Does the server change the timestamp on retry?
- Is webhook emission time replaced by receipt time?
- Are consumers allowed to use timestamps as event ordering?

**A valid timestamp does not guarantee total ordering.** If resource change order matters, use `resourceVersion`/a sequence with clear semantics instead of comparing `updatedAt` alone.

## 12. Semantic compatibility: fewer renames, more breakages

Semantics is the **actual meaning** that the producer commits to and the consumer relies on.

Suppose an API always returns:

```json
{"availableQuantity":10}
```

In v1, `availableQuantity` is **the quantity immediately sellable from the main warehouse**. In v2, it is **total unsold stock including reserved warehouses**, still an integer. A client may display "10 items left" and accept orders that cannot be fulfilled.

### A table of semantic changes without schema changes

| Field/concept | Old meaning | New meaning | Risk |
|---|---|---|---|
| `totalAmount` | Total payable | Total before discount | Wrong charge |
| `stockAvailable` | Available for immediate delivery | Can be restocked in 7 days | Wrong delivery promise |
| `status:"completed"` | Recorded and reconciled | Request received, still processing | Premature downstream action |
| `customerId` | Purchasing party | Delivery contact person | Wrong ownership/permission |
| `createdAt` | Commit timestamp | Client self-reported time | Wrong reconciliation time |
| `isActive` | Has access rights | Not soft-deleted | Authorization vulnerability |
| `discount` | Monetary amount | Percentage | Wrong price calculation |
| `shippingDays` | Business days | Calendar days | Wrong SLA expectations |

**If consumers use values to make business decisions**, a change in meaning can be more severe than a parse error: the system keeps running and produces hard-to-detect wrong results.

### Semantic contracts need examples

```text
totalAmountMinor:
  - Unit: minor unit of currency per system convention
  - Meaning: final remaining amount payable
  - Includes: applied discounts, taxes
  - Excludes: refunds executed after payment
  - Non-negative unless a credit adjustment applies per contract
```

This is an illustrative description. Details such as **taxes, exchange rates, refunds, and rounding** must be defined according to real business rules, not invented from the schema.

## 13. What is behavioral compatibility?

API **behavior** encompasses what consumers observe when making one or more calls:

- Which methods and resources create/update/delete.
- HTTP statuses, headers, bodies, links, redirects, and error codes.
- Handling of retries, timeouts, idempotency, and repeated effects.
- Side effects: DB writes, emitting webhooks, sending emails, charging money.
- Workflow states, preconditions, and valid state transitions.
- Data ordering/paging, cursors, total counts, and filtering behavior.
- Authentication/authorization permissions, data visibility, and tenant isolation.
- Concurrency conditions, `ETag`, `If-Match`, and transactions.
- When results become visible, whether polling or waiting for events is required.
- Operational commitments such as rate limits, deadlines, availability, and ability to serve a valid request.

An API can keep its schema intact while changing one of these behaviors, causing old clients to fail.

### Behavior has history

Do not look only at **a single response**. For example, a client:

1. Calls `POST /orders`.
2. If it receives `201`, reads `Location`.
3. Calls `GET Location` to display the order.
4. On failure, retries with the old `Idempotency-Key`.

If the new server turns POST async, returns `202`, and no longer provides the same kind of `Location`, **the old interaction sequence no longer works** even though the request body did not change.

## 14. HTTP status codes: a small change breaks the workflow

A v1 endpoint creates an order synchronously:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"cartId":"cart_71"}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_2048
Content-Type: application/json

{"id":"ord_2048","status":"confirmed"}
```

Server v2 switches to async processing:

```http
HTTP/1.1 202 Accepted
Location: /v1/order-jobs/job_71
Content-Type: application/json

{"jobId":"job_71","status":"queued"}
```

This is a **behavioral change**, not just a status swap. Old clients may:

- Treat `202` as an error because they only accept `201`.
- Read `Location` as an order URI, when it is now a job URI.
- Attempt shipping immediately even though the order does not exist yet.
- Retry the request because `orderId` is missing.

**Do not switch synchronous → asynchronous silently.** You must provide a separate contract, opt-in/new version, or tested migration, along with job status, idempotency, and final outcome handling.

### Not every status change is breaking

A `204 No Content` replacing `200` might still be safe if consumers only check 2xx and never read the body; however, it will be breaking if consumers always call `response.json()`. Compatibility depends on **commitments and how consumers use the API**, not which code looks "cleaner".

## 15. Errors: same status with a different machine code also breaks compatibility

v1 error response:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/order-not-cancellable",
  "title":"Order cannot be cancelled",
  "status":409,
  "code":"ORDER_NOT_CANCELLABLE"
}
```

V2 still returns `409` but changes `code` to `INVALID_ORDER_STATE`. An old client might use `ORDER_NOT_CANCELLABLE` to open a user support dialog and now falls into the generic error handler.

### Errors are also a contract

- HTTP status must match the published error category.
- Machine codes, Problem Details `type` URIs, and extension fields need a stability/versioning policy.
- `title`/`detail` may be localized; **do not use message text to drive control logic**.
- Preserve or document `Retry-After`, `WWW-Authenticate`, `ETag`, and related headers.
- Do not turn a `403` permission error into a `409` containing sensitive state information.
- Do not change `404` into an error that leaks resource existence when policy requires hiding it.
- Changing from `429` to `503` can make clients retry differently, affecting system load.

**Error compatibility is just as important as success response compatibility**, because many errors occur specifically when the system is degraded.

## 16. Retries, idempotency, and side effects

An endpoint `POST /v1/payments` uses `Idempotency-Key` and guarantees that retrying with the same key will not charge twice. V2 still accepts the header and returns the same JSON schema, but **deletes idempotency records after 1 minute instead of 24 hours**. A client can retry after 2 minutes during a network outage and create a second transaction.

That is a **breaking behavioral change** even when the schema does not change.

| Rule | Old | New | Potential impact |
|---|---|---|---|
| Idempotency retention | 24 hours | 1 minute | Late retries, double effects |
| Retryable error | `503` + Retry-After | `500` with no guidance | Retry storm, poor UX |
| Timeout | 10 seconds | 1 second | Valid clients fail to complete |
| Duplicate POST | Replay cached result | Return error 409 | Client recovery breaks |
| Webhook retry | 24 hours | 1 hour | Long subscriber outages lose events |
| Event delivery | At-least-once | Best-effort without retry | Lost events |

Behavioral compatibility must be evaluated under **timing and network failures**, not just the happy path.

### "Idempotent" is not just adding a header

If v2 returns the stored response yet still calls the downstream provider twice, **the idempotency contract is broken**. Similarly, if v2 maintains business uniqueness but stops replaying results and old clients cannot reconcile, **the request contract experience** can be broken.

## 17. Pagination, filtering, and sorting: lists are part of behavior

Suppose:

```http
GET /v1/orders?limit=20&status=confirmed HTTP/1.1
```

V1 sorts by `createdAt DESC, id DESC` by default. V2 switches to `updatedAt DESC`, while the response remains:

```json
{
  "items":[{"id":"ord_2"},{"id":"ord_1"}],
  "nextCursor":"opaque-token"
}
```

The schema is identical, yet changes in sorting can:

- Cause items to reappear or be skipped when clients stitch pages together.
- Unexpectedly alter screen ordering.
- Break incremental synchronization.
- Invalidate old cursors.

### Hidden contracts to watch for

- Is `limit` a maximum, exact count, or suggestion? What is the default?
- Which tie-breaker stabilizes ordering?
- Which filters, sort, tenant, and authorization scope is a cursor bound to?
- Is `totalCount` exact or approximate?
- Is filter `status=confirmed` case-sensitive?
- Do nulls sort first or last?
- How is new data appearing between two pages handled?
- Does a list return results after authorization filtering or before?

**Do not change sort or filter interpretation silently** if consumers are permitted to rely on those semantics. If ordering was previously not guaranteed, state that clearly instead of letting consumers infer it from a sample response.

## 18. Changing update rules: PUT, PATCH, and field semantics

V1 allows:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-rev-7"

{"shippingAddress":{"city":"Đà Nẵng"}}
```

Some v2 changes that can be breaking:

- Changing `null` from delete field to ignore.
- Changing `PATCH` from merge-patch to full resource replacement.
- No longer honoring `If-Match`, causing lost updates.
- Changing default from keeping missing fields to resetting them.
- Accepting edits to `totalAmount` (a server-owned field), creating authorization bugs.
- Changing from atomic PATCH to partial application while returning success.
- Changing conflict policy from `412` to `200` without updating the data.

**A request JSON that still parses does not prove that the update has compatible behavior.** The contract must specify the method, media type, omission/null semantics, status codes, ETag, and transaction boundaries.

### Example of changing an operator in an endpoint

```http
POST /v1/inventory/sku_51/adjustments HTTP/1.1
Content-Type: application/json

{"delta":2}
```

If v1 means "increase inventory by 2" and v2 means "set inventory to 2", the structure does not change, yet the semantics and side effects change completely. You cannot fix that by bumping `schemaVersion` and hoping consumers figure it out.

## 19. Authentication and authorization also have evolving contracts

API v1 lets a token with scope `orders:read` view orders belonging to the current tenant. V2 suddenly requires an additional scope `orders:read:extended` on the same endpoint without a migration phase.

The response schema has not changed, yet old clients start receiving `403`. That is an **access behavior** change and affects compatibility.

However, a distinction must be made:

- **Fixing an authorization vulnerability** that previously allowed reading the wrong tenant is a **security-necessary** behavioral change; you must not keep a vulnerability just for "compatibility".
- **Tightening valid published permissions** may require notice, approvals, a scope-granting plan, or versioning.
- **Changing auth mechanisms** from API keys to OAuth requires migration even if resource paths and bodies do not change.
- **Reducing personal data** due to privacy requirements can change responses; prioritize safety and legal compliance, while still providing an allowable transition path.
- **Swapping 401/403/404** can affect UX, auth refresh, enumeration privacy, and retries.

Compatibility is not a reason to keep insecure behavior, but **the API team must recognize it as a contract change** and manage and communicate it accordingly.

## 20. Caching, ETag, and freshness are observable behavior

An API can keep the same JSON shape while changing:

```http
Cache-Control: private, max-age=60
ETag: "order-rev-7"
```

to:

```http
Cache-Control: no-store
```

This may be a valid security change, yet it impacts cache hits, latency, and offline clients. Conversely, increasing TTL from 30 seconds to 1 hour can leave users seeing stale data longer, violating freshness expectations.

Changes to review:

- `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, and `304` conditions.
- Cache keys by user, tenant, field selection, and Authorization.
- Endpoints that were previously cacheable and are no longer.
- Invalidation delay after updates.
- Stale-while-revalidate if present, along with allowed conditions.
- Whether private responses could be pushed into a shared cache.

**A cache optimization must not alter data visibility or freshness in violation of the contract.** Some caching changes do not require a version bump, but still need testing against conditions consumers actually rely on.

## 21. Webhooks and events: metadata shares the same three layers of compatibility

A v1 webhook:

```json
{
  "eventId":"evt_100",
  "type":"order.shipped",
  "schemaVersion":"1.0",
  "resourceVersion":18,
  "occurredAt":"2026-11-27T08:10:04Z",
  "data":{"orderId":"ord_2048","status":"shipped"}
}
```

A v2 change can break:

- **Syntax:** `data` changes from object to array, or `schemaVersion` switches between number and string.
- **Semantics:** `occurredAt` changes from when the status committed to when the webhook was sent.
- **Behavior:** each retry emits a new `eventId`, so the consumer inbox can no longer deduplicate effectively.
- **Ordering behavior:** previously events followed aggregate sequence, now there is no guarantee.
- **Security:** the new payload contains more PII than the granted subscription permissions allow.
- **Reliability:** webhook retry retention is shortened, and ACK semantics change.

### Do not confuse version types

```text
schemaVersion      -> how to read the payload
resourceVersion    -> resource state version
specversion        -> event envelope spec version (e.g., CloudEvents)
apiVersion         -> public API version when used by the contract
```

Incrementing `resourceVersion` does not automatically require changing `schemaVersion`. Incrementing `schemaVersion` also does not mean an event is newer in time or business state. **Event compatibility must be tested with consumers that may replay history and receive duplicates or out-of-order events.**

## 22. Reliability and performance also belong partially to the contract

Not every 5 ms latency fluctuation is a breaking change. However, if the API has published:

- Maximum 50 items/batch.
- Rate limit rate/window.
- Expected deadline/timeout for synchronous operations.
- Safe retry capability for 24 hours.
- Data freshness in the read model.
- Post-write consistency level (read-your-writes).
- Job result retention time.
- Backpressure policy when the system is overloaded.

then significantly changing these values can be a **behavioral/operational compatibility** issue requiring review.

For example, reducing `maxBatchSize` from 50 to 10 causes an old client sending 40 items to be rejected even though the JSON is syntactically valid. This can be classified as both a **validation contract (syntax/constraint)** and **accepted behavior** change at the same time.

### SLO is not the only test

An API with a p99 SLO under 500 ms does not mean every large request must always stay under 500 ms. You need to describe **workload, payload limits, caller tiers, and error budgets** for evaluation. Compatibility does not mean performance must stay identical forever, but **critical operational commitments to consumers must not be broken silently**.

## 23. Classifying changes with the three-layer matrix

| Change | Syntax | Semantics | Behavior |
|---|---|---|---|
| Change `price` integer to object | **Risky** | Possibly | Possibly |
| Add optional response field | **Depends on strict reader** | Possibly | Possibly |
| Require new request field | **Breaking for old clients** | Possibly | Yes |
| Change `amount` unit while keeping integer | Unchanged | **Breaking** | Possibly |
| Add unknown status enum | **Depends on schema** | **Needs definition** | Possibly |
| Change `201` to `202` | Response body may change | Yes | **Breaking** |
| Change error code `ORDER_LOCKED` | Shape unchanged | **Yes** | **Yes** |
| Reduce retry TTL | No | Possibly | **Breaking** |
| Change default sort | No | Possibly | **Breaking** |
| Change cursor semantics | Possibly not | Yes | **Breaking** |
| Stop checking `If-Match` | No | Yes | **Breaking / correctness bug** |
| Add sensitive field to webhook | Possibly | Yes | **Privacy/permission violation** |
| Change required scope | No | Possibly | **Breaking** |
| Reduce `maxBatchSize` | Schema constraint changes | Yes | **Breaking** |
| Fix cross-tenant read bug | Not necessarily | Possibly | Yes, but **mandatory for security** |
| Add a separate new endpoint | Usually does not break old endpoints | No if separate | Usually compatible |

These cells **are not automatic verdicts**. For example, "adding an optional field" can be breaking for a strict consumer yet completely safe for a tolerant consumer. Making a decision requires knowing **which consumers are covered by the support commitment**.

## 24. Case study: evolving an order total calculation API

Suppose in v1:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

```json
{
  "id":"ord_2048",
  "subtotal":280000,
  "discount":30000,
  "totalAmount":250000,
  "currency":"VND",
  "status":"confirmed"
}
```

The v1 contract states that `totalAmount` is the **final payable amount after discount**, and `discount` is the discount amount, not a percentage. The checkout client uses `totalAmount` to confirm payment.

### Proposal A: add a new field

```json
{
  "id":"ord_2048",
  "subtotal":280000,
  "discount":30000,
  "totalAmount":250000,
  "currency":"VND",
  "status":"confirmed",
  "taxBreakdown":[]
}
```

If consumers ignore unknown fields, the new field is non-sensitive, and old meanings remain intact, this can be an **additive compatible change**. Strict decoders and output size need testing.

### Proposal B: change the meaning of `totalAmount`

```json
{
  "id":"ord_2048",
  "subtotal":280000,
  "discount":30000,
  "totalAmount":280000,
  "currency":"VND",
  "status":"confirmed"
}
```

The body still has the same schema. Yet old checkout will ask the user to pay 280,000 instead of 250,000. This is a **breaking semantic change**; you must preserve the v1 field or create a new field/version with migration.

### Proposal C: async order creation

Previously `POST /orders` returned 201 immediately; now it returns 202 and a job. Old clients cannot get `orderId` on the first call. This is a **breaking behavioral change**. It is better to support opt-in async or a separate endpoint/version.

### Proposal D: reduce batch max size

If `POST /orders:batchGet` drops from 50 to 10 IDs, an integration sending 40 IDs will fail even though the route name did not change. This is a **breaking validation/behavior change** if the limit of 50 was published.

### Proposal E: fix a security bug

An endpoint accidentally returns another tenant's order. The new version returns 404 for unauthorized resources. A client that exploited the buggy behavior will stop working, but **that does not mean the vulnerability must be preserved**. Fix it, monitor, communicate appropriately, and update security tests.

## 25. Designing new fields when meanings need to change

Instead of silently changing the meaning of `totalAmount`, you can add explicitly named fields:

```json
{
  "id":"ord_2048",
  "subtotalAmountMinor":280000,
  "discountAmountMinor":30000,
  "payableAmountMinor":250000,
  "currency":"VND",
  "totalAmount":250000
}
```

During the transition phase:

1. **Keep `totalAmount` with its v1 meaning** for old consumers.
2. Add clearly named fields with defined permissions and units.
3. Update documentation/SDKs; new clients use `payableAmountMinor`.
4. Measure old field usage via appropriate telemetry (without logging PII).
5. Announce deprecation and the planned end-of-support date per policy.
6. Remove/change the old field only in a new version or once migration is verified with evidence.

**Do not** send both fields while computing them differently due to inconsistent data sources. Within one representation, synonymous or related fields must satisfy published invariants.

## 26. What can OpenAPI describe and what is missing?

An illustrative OpenAPI contract excerpt:

```yaml
paths:
  /v1/orders/{orderId}:
    get:
      summary: Get a visible order
      description: >
        Returns only orders the caller may read in the selected tenant.
        totalAmount is the final payable amount, after applied discounts,
        expressed in minor currency units according to the API contract.
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order details in the caller's authorized scope
          content:
            application/json:
              schema:
                type: object
                required: [id, totalAmount, currency, status]
                properties:
                  id: {type: string}
                  totalAmount:
                    type: integer
                    description: Final payable amount in minor units.
                  currency: {type: string}
                  status:
                    type: string
                    enum: [draft, confirmed, shipped]
        '401':
          description: Authentication required
        '403':
          description: Operation not permitted
        '404':
          description: Not visible or not found
```

This is an **illustrative excerpt**, lacking the components/security schemes/schemas needed for a complete OpenAPI document.

OpenAPI can help verify **routes, methods, parameters, media types, types, required fields, status codes, and documentation**, but **cannot prove on its own**:

- Whether `totalAmount` matches the final payable amount in the database.
- Whether a POST commits only one business effect on retry.
- Whether tenant A cannot read tenant B's orders.
- Whether sorting is stable across pagination.
- Whether webhooks preserve event IDs across redeliveries.
- Whether a `202` response provides a proper job and status when processing takes long.

These require **invariants, tests, traces/metrics, and operational checks**.

## 27. Do not use schema diff as the sole proof

A diff tool may classify:

```text
Added optional response property: likely non-breaking
Removed required response property: breaking
Changed response property type: breaking
Added required request field: breaking
```

This is useful for filtering **structural** issues. However:

- Adding an enum value can be breaking for exhaustive switches.
- Adding an optional response property can be breaking for strict readers.
- Changing a description from "gross" to "net" is a semantic break that tools miss if descriptions are not read/compared.
- Changes to timeouts, Retry-After, auth policies, or default sorts may not appear in the schema.
- Changing a default can also alter actual behavior.
- Changes to nullable/required should be evaluated in both **request and response directions**.

**Schema diff is an input signal**, not the final verdict. It must be combined with behavioral tests and consumer impact analysis.

## 28. Consumer-driven contract testing

In a multi-consumer environment, the provider does not always know which fields or behaviors consumers use. **Consumer-driven contracts** let each consumer describe the expectations the provider must uphold.

For example, the checkout consumer expects:

```text
Given:
  Order ord_2048 belongs to the caller's tenant
  subtotalAmount = 280000
  discountAmount = 30000

When:
  GET /v1/orders/ord_2048

Then:
  status = 200
  Content-Type = application/json
  body.totalAmount = 250000
  body.currency = "VND"
  body.status = "confirmed"
  no fields from other tenant
```

This test verifies **amount semantics**, not just integer type. If the client needs to retry POST, the contract must also test response loss, idempotency, and actual side-effect counts.

### Three expectation categories

| Category | What does the consumer publish? | How does the provider verify? |
|---|---|---|
| Syntax | Which fields/types/media types exist? | Validator/decoder/schema fixtures |
| Semantics | What do fields mean, which invariants hold? | Domain fixtures, property tests, data comparisons |
| Behavior | Which call sequences and errors/side effects occur? | Integration tests, fault injection, state machine tests |

**A consumer may rely on behavior not committed in the public contract**, such as an unspecified sort order. When discovered, decide whether to **formalize the contract** or **fix the consumer not to rely on the assumption**, rather than treating every accidental behavior as an immutable constraint.

## 29. Test pyramid for compatibility

```mermaid
flowchart TD
  A["Proposed API change"] --> B["Schema/OpenAPI diff + codegen checks"]
  B --> C["Semantic fixtures + property/domain tests"]
  C --> D["Consumer-driven contract tests"]
  D --> E["Integration tests across HTTP/database/broker"]
  E --> F["Fault injection: retry, timeout, concurrency"]
  F --> G["Canary + consumer/tenant/version metrics"]
  G --> H["Controlled rollout"]
```

Not every change needs to run the same massive test suite, but **changes risking money, permissions, async operations, or idempotency** require deeper verification than adding a display field.

### Syntactic test example

```typescript
// Pseudocode validation: old decoder must read new response
test("old consumer can decode new order response", () => {
  const newResponse = {
    id: "ord_2048",
    totalAmount: 250000,
    currency: "VND",
    status: "confirmed",
    displayLabel: "Order 2048"
  };
  expect(() => oldClientDecoder(newResponse)).not.toThrow();
});
```

### Semantic test example

```typescript
test("totalAmount still means final payable", async () => {
  const order = await createOrderWithDiscount({
    subtotal: 280000, discount: 30000, currency: "VND"
  });
  const response = await getOrderAsOwner(order.id);

  expect(response.body.totalAmount).toBe(250000);
  expect(response.body.currency).toBe("VND");
});
```

### Behavioral test example

```typescript
test("same payment intent does not charge twice on response loss", async () => {
  const key = "pay-intent-2048";
  await sendPaymentAndDropResponse({ key, intentId: "pi_2048" });
  await retryPayment({ key, intentId: "pi_2048" });

  expect(await countCommittedCaptures("pi_2048")).toBe(1);
});
```

This is **pseudocode**, not runnable without fixtures/a server. The key point is that **each layer needs its own evidence**, not just assertions on JSON shape.

## 30. Deployment-direction compatibility matrix

A system may need to test four combinations:

| Consumer | Provider | Question |
|---|---|---|
| Client v1 | Server v1 | Working baseline |
| Client v1 | Server v2 | Does the new server break old clients? |
| Client v2 | Server v1 | Does the new client work before server rollout completes? |
| Client v2 | Server v2 | Is the target state correct? |

For events/queues, also add:

- Consumer v1 reading messages from producer v2.
- Consumer v2 reading historical messages from producer v1.
- Consumer v2 reading both old snapshots and deltas if required.
- Consumer v1 handling unknown event types per policy without causing infinite queue retries.

**If producers and consumers deploy independently**, you must not test only the latest pair. Mobile clients do not upgrade simultaneously; scheduled jobs or data lake readers may process old data months later.

## 31. Negative test scenarios and failure cases

A schema-compatible change may fail only in rare edge cases:

| Scenario | Layer to observe | Risk |
|---|---|---|
| Response adds unknown field | Syntax | Strict decoder fails |
| Enum has new value | Syntax/semantics | No safe handling branch |
| Field changes from missing to null | Syntax/semantics | Null dereference or unintended deletion |
| `amount` changes unit | Semantics | Wrong invoice/charge |
| Filter changes case sensitivity | Semantics/behavior | Different result set |
| Default sort changes | Behavior | Duplicate/missing items across pages |
| `POST` returns 202 instead of 201 | Behavior | Client assumes completion |
| Retrying same key no longer replays | Behavior | Double effect/reconciliation failure |
| `ETag` no longer returned | Behavior | Concurrency/cache workflow breaks |
| `If-Match` ignored | Behavior | Lost update |
| `403` changed to detailed `409` | Behavior/security | Out-of-scope state leakage |
| Webhook retry assigns new ID | Behavior | Inbox fails to deduplicate |
| Event timestamp changes meaning | Semantics | Wrong reporting times |
| API tightens quota | Behavior/operations | Valid clients receive 429 |
| Server rolls back mid-operation | Behavior | Response and side effect inconsistent |
| Shared cache omits tenant scope | Security/behavior | Cross-tenant data leak |

### Selecting failure tests by impact path

Testing only "got 200 response" is not enough. For payments, inject faults **after commit but before response**. For batches, inject faults when some items have completed. For webhooks, inject faults **after receipt but before ACK**. For pagination, inject updates between two pages. For authorization, swap owner/tenant and verify denied behavior.

## 32. Rollout strategy: expand → migrate → contract

When a change risks breaking consumers, a usually safe strategy is **expand first, migrate consumers, then contract**.

```mermaid
flowchart LR
  A["Expand: add compatible representation/capability"] --> B["Migrate: clients/SDKs transition gradually"]
  B --> C["Measure: gather evidence old consumers moved off"]
  C --> D["Contract: remove old behavior per schedule/version"]
```

Example of changing `totalAmount` to `payableAmountMinor`:

1. **Expand:** add `payableAmountMinor`, keep old `totalAmount`.
2. **Migrate:** update docs/SDKs and consumers you control.
3. **Observe:** measure endpoint/version usage, consumer telemetry, and decode/behavior errors; avoid tracking PII.
4. **Contract:** announce deprecation/sunset, then retire the old field/endpoint when policy allows.

### What if you do not know all consumers?

Public APIs often have uncontrolled consumers. You need to:

- Minimize breaking changes within the same version.
- Use a new version and a parallel support window when needed.
- Publish a migration guide with request/response/error examples.
- Test against popular language SDKs and known consumer contracts.
- Canary by app version/client ID where permitted, monitoring error rates.
- Maintain a feature-flag/route rollback mechanism if regressions appear.

**Do not simply flip a flag and assume a change is safe** if data has already been written under a new meaning that rollback cannot reverse. Proper data/event migration, dual-write, or recovery plans are required.

## 33. Versioning: when is a new API version needed?

Versioning is a tool to **separate contracts that cannot coexist**. Not every change requires `/v2`; nor does using `/v2` guarantee compatibility is solved.

Common approaches:

| Approach | Example | Benefit | Trade-off |
|---|---|---|---|
| URI major version | `/v1/orders`, `/v2/orders` | Clear, easy to route/document | Multiple parallel endpoints |
| Media type / Accept version | `Accept: application/vnd.example.orders.v2+json` | Stable URLs | Complex negotiation/tooling/caching |
| Header version | `API-Version: 2026-11-27` | Decouples version from URI | Requires consistent client/proxy handling |
| Date-based API version | `2026-11-27` | Easy to pin a contract snapshot | Needs support/retention policy |
| Additive evolution without bump | Add optional field | Low friction | Must prove non-breaking |

### Choosing a version by breaking surface

A change typically needs a new version or explicit opt-in/transition path when:

- Changing required types/formats that old clients cannot read.
- Changing field meanings or units while keeping the same name.
- Switching sync to async, changing workflow statuses/URIs.
- Changing required request inputs without a compatible default.
- Changing pagination/cursor semantics that cannot be read in parallel.
- Changing idempotency/transaction conditions that old clients depend on.
- Changing incompatible event types/schemas that cannot both be supported.

**Versioning must protect promised behavior**, not just JSON schemas. A server with two URLs reading data whose meaning has changed underneath can still break both v1 and v2 clients.

## 34. Does Semantic Versioning decide automatically?

**Semantic Versioning (SemVer)** generally distinguishes major/minor/patch based on changes to a **defined public API**. However, HTTP and integration APIs also involve runtime behavior, data dependencies, schemas, auth, events, SLOs, and client versions.

- **Patch** can be a bug fix; if a bug leaked data, it must be fixed even if some clients relied on it.
- **Minor** is usually for compatible additions, yet adding an enum value can be incompatible with strict consumers.
- **Major** is for breaking contracts per policy; however, switching to `/v2` does not automatically fix v1 clients.

If using SemVer, you must **define the full public contract**: field meanings, status codes, retry behavior, auth scopes, validation, and events. Simply saying "the schema did not change so it's a patch" is insufficient.

**Some APIs use date-based versioning or stability policies outside SemVer**; what matters is consistency, documentation, and commitments to support older versions.

## 35. Deprecation, sunset, and change communication

When preparing to retire old behavior:

1. **Announce** the exact endpoints/fields/behaviors being changed.
2. Describe the **replacement** and before/after examples.
3. State the deprecation start date and **end-of-support milestone** if applicable.
4. Provide a migration guide for SDKs/consumers.
5. Monitor old-version usage telemetry (with data protection).
6. Coordinate partner support and rollback plans.
7. Determine whether stored **historical responses/cursors/jobs/events** still need support after sunset.
8. Once retired, return clear errors without leaking unauthorized data.

### Deprecation headers

HTTP provides header mechanisms such as `Deprecation`, `Sunset`, and `Link` for documentation/migration, but **how and when they are supported must follow the relevant specifications and client capabilities**. Do not assume merely adding headers makes consumers update themselves. APIs still need changelogs, partner notifications, and real testing.

A contextual illustrative example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1796083200
Sunset: Thu, 31 Dec 2026 00:00:00 GMT
Link: <https://api.example.test/docs/migrate-orders-v2>; rel="deprecation"
```

The timestamps and URL above are **examples only**; do not treat them as a real retirement schedule. Some clients ignore these headers, and HTTP-date/structured dates must be generated in the exact format required by their respective specifications.

## 36. Contract change review workflow

When a pull request modifies an API, the following decision flow can be used:

```mermaid
flowchart TD
  A["Proposed API change"] --> B["List consumers, request, response,<br/>event, and error contracts"]
  B --> C{"Schema/format/validation changed?"}
  C --> D["Schema diff + parse/codegen tests"]
  D --> E{"Field meaning, unit,<br/>enum, or default changed?"}
  C -->|No| E
  E --> F["Semantic examples + domain invariant tests"]
  F --> G{"Flow, status, auth, retry,<br/>ordering, or side effects changed?"}
  E -->|No| G
  G --> H["Behavioral/integration/fault tests"]
  H --> I{"Old client with new server<br/>still satisfies contract?"}
  G -->|No| I
  I -->|Yes| J["Canary + monitor + rollout"]
  I -->|No| K["Expand-migrate-contract,<br/>opt-in, or major version"]
```

This diagram is only a **verification framework**. Schema/semantic/behavior steps must match the change; do not skip semantic tests just because the schema did not change.

### Sample change review template

```text
Change:
  GET /v1/orders adds shippingEta field

Consumer direction:
  Server v2 -> Client v1

Syntax:
  Add optional string field; test strict JSON decoders

Semantics:
  shippingEta is the estimated instant with UTC offset;
  null/missing and precision semantics are published

Behavior:
  No change to status, sort, caching, retries, or ownership checks

Compatibility evidence:
  OpenAPI diff; old SDK tests; semantic fixtures;
  canary by client version; measure 4xx/5xx/decoder errors

Rollout:
  Feature flag; monitor; fallback; updated docs
```

This template helps avoid calling a change "non-breaking" without recording **evidence, assumptions, and test scope**.

## 37. List of common anti-patterns

| Anti-pattern | Problem | Replacement |
|---|---|---|
| "Valid JSON parse means compatible" | Ignores semantics/behavior | Test all three layers |
| "Adding fields is always safe" | Strict readers can fail | Consumer tolerance tests |
| "Bumping SchemaVersion is enough" | Clients do not automatically understand new meanings | Migrations and versioned semantics |
| Changing currency unit without renaming field | Silent wrong transactions | New field/version with clear unit |
| Using error messages to drive logic | Translating text breaks clients | Stable code/type |
| Changing 201 to 202 "because both are 2xx" | Async workflow differs | Explicit async contract |
| Changing default sort without announcing | Duplicate/missing pagination | Sort/tie-breaker contract |
| Changing null/missing in PATCH | Wrongly deleting/keeping fields | Clear media-type semantics |
| Adding enum without UNKNOWN fallback | Consumer crashes or acts wrongly | Open/closed enum policy |
| Running only schema diff | Misses business bugs | Semantic/behavior tests |
| Testing only client v2 with server v2 | Misses old clients | Cross-version matrix |
| Testing only happy-path GET | Misses errors, retries, races | Fault-injection tests |
| Changing permissions and calling it "schema-safe" | Clients receive 403 | Security migration review |
| Keeping vulnerabilities for backward compatibility | Continued insecurity | Fix safely + communicate |
| Increasing cache TTL arbitrarily | Stale/private data issues | Freshness/privacy contract |
| Bumping `/v2` while sharing altered v1 semantics | v1 still breaks | Separate logic/representation |
| Sunsetting without migration path | Partners suddenly break | Changelog, headers, support |
| Not measuring consumer usage | Unaware old clients still exist | Controlled telemetry |
| Claiming "100% compatible" without knowing consumers | Unverified promise | Document scope/evidence/risks |

## 38. Scenario exercises

Use a hypothetical orders API with active v1 clients. The v1 schema specifies `totalAmount` as an integer in minor currency units representing the **final payable amount after discount**; `POST /orders` returns `201` with an order URI; `GET /orders` sorts by `createdAt DESC, id DESC`; `PATCH` honors `If-Match`. Every assessment must consider the three layers: syntax, semantics, and behavior.

**Question 1.** The API adds `"displayLabel"` to the response. Why can it not yet be guaranteed non-breaking?

**Question 2.** `totalAmount` stays an integer but changes to pre-discount total. Which layer is broken and why is it dangerous?

**Question 3.** The server requires a new request field `deliveryWindow`. Client v1 only sends `cartId`. What kind of change is this?

**Question 4.** The `nickname` field was previously usually absent; now it is always `null`. What errors can this cause?

**Question 5.** The server returns `status:"on_hold"` instead of only the three old enum values. What needs to be checked?

**Question 6.** POST previously returned `201` with an order URI; now it returns `202` with a job URI. Can this be treated as merely a status code change?

**Question 7.** The server changes error code `ORDER_NOT_CANCELLABLE` to `INVALID_STATE` while keeping `409`. Can clients be affected?

**Question 8.** The API changes the default sort of a GET collection. JSON shape and field types stay unchanged. Where is the compatibility risk?

**Question 9.** The server shortens `Idempotency-Key` replay retention from 24 hours to 1 minute. Why is this concerning?

**Question 10.** The API changes `PATCH` with `null` from "remove field" to "keep unchanged". Which layers are involved?

**Question 11.** A provider emits webhook retries with a new event ID each time, keeping the schema unchanged. Why might consumers process duplicates?

**Question 12.** Old client uses a strict decoder, new client uses a tolerant decoder. Adding an optional response field is compatible with which client?

**Question 13.** The backend team only has schema diff and JSON processing unit tests. What is missing to declare safety?

**Question 14.** The mobile team deploys client v2 before server v2 is live in all regions. Which version pair needs extra testing?

**Question 15.** The API fixes a bug allowing cross-tenant order reads, causing an old client to receive 404. Should the vulnerability be kept to avoid a breaking change?

**Question 16.** V2 adds `payableAmountMinor` and keeps `totalAmount` with its old meaning. Which step of the evolution strategy is this?

**Question 17.** A consumer uses `updatedAt` to order webhooks, but the producer changes the timestamp's meaning. What should be done?

**Question 18.** The API changes `Cache-Control: private, max-age=30` to `public, max-age=3600` for personal order data. What issue exists beyond compatibility?

**Question 19.** A team claims "we moved to `/v2` so nothing can break." What still needs to be proven?

**Question 20.** A client checks all 2xx responses, never reads the body, and does not rely on Location. Is changing `200` to `204` necessarily breaking?

### Answers and explanations

1. A **strict decoder** can reject unknown fields; in addition, data permissions, payload size, and old field meanings must be checked.
2. **Semantic breaking change**; checkout may charge the wrong amount even though syntax is completely preserved.
3. **Breaking syntactic/validation and request-acceptance behavior**; client v1 does not send the new required field.
4. Nullable/absence semantics changed; clients may suffer null dereferences or misinterpret "value explicitly provided".
5. Check **enum schema, exhaustive switches, safe fallback, and business meaning** of `on_hold`; there are both syntactic and semantic/behavioral risks.
6. **No.** Changing sync → async, Location/resource, polling, and completion timing all alter behavior.
7. **Yes.** Clients may branch on machine codes. Errors are also part of the contract, not just status codes.
8. **Behavior**: ordering, cursors, pagination, and incremental sync can differ even though JSON does not change.
9. Late retries may be treated as new operations; risks **double business effects** and loss of reconciliation.
10. **PATCH semantics and behavior**, potentially also media type/validation; a parseable request still updates incorrectly.
11. Inbox deduplication by event ID will treat each delivery as a new event; breaks **at-least-once processing safety**.
12. Usually safer with **tolerant clients**, potentially breaking for **strict clients**. Must test real consumers.
13. Missing **semantic fixtures, behavioral/integration tests, error/retry/concurrency flows, canary, and consumer matrix**.
14. **Client v2 with Server v1** during mixed rollout; you must still test client v1 with server v2 as well.
15. **No.** Security and tenant isolation take priority; fix the vulnerability, then manage the change and communication appropriately.
16. **Expand**, creating a clearly named field while supporting the old representation prior to migration.
17. Do not use a redefined timestamp for ordering; define a **resourceVersion/sequence**, update consumers, and migrate properly.
18. Severe **data leakage via shared cache**; proper cache scoping/permissions are required and private representations must not be publicly cached.
19. Must prove **v1 keeps its contract**, v2 has clear semantics/behavior, and routing/caching/SDKs/tests and the transition phase work.
20. **Not necessarily.** If body/headers are unused by the consumer and allowed by the contract, it can be compatible. However, other consumers and endpoint promises must be evaluated.

## 39. Pre-release API change checklist

- [ ] Listed consumers and **compatibility directions** to preserve (old client ↔ new server, producer ↔ consumer).
- [ ] Checked **schema/format/validation** for requests and responses, not just JSON parsing.
- [ ] Identified new fields, removed fields, nullability, required flags, defaults, and enum behavior.
- [ ] Checked **meaning**, units, timezones, rounding, ownership, and invariants of old data.
- [ ] Checked HTTP statuses, headers, error codes, `Location`, and Problem Details.
- [ ] Checked sync/async workflows, state transitions, side effects, and retry outcomes.
- [ ] Checked sorting, pagination, filtering, cursors, and consistency semantics.
- [ ] Checked `PUT/PATCH`, `If-Match`, null/omission, and atomic updates.
- [ ] Checked scope/role/auth changes and ensured no unauthorized data exposure.
- [ ] Checked caching, ETag, Vary, freshness, and tenant isolation.
- [ ] Checked idempotency keys, retention, webhook/event IDs, retries, and error outcomes.
- [ ] Checked batch/query sizes, quotas, rate limiting, and deadlines where committed.
- [ ] Ran schema diff **and** semantic/business fixtures **and** behavioral integration tests.
- [ ] Ran the compatibility matrix across client/server combinations that can coexist.
- [ ] Tested against strict/tolerant decoders and relevant language SDKs.
- [ ] Ran error/timeout/concurrency tests when changes involve side effects or consistency.
- [ ] Defined consumer migration, rollout/canary, telemetry, and rollback plans.
- [ ] Prepared changelog, deprecation/sunset policy, and migration guides for breaking changes.
- [ ] Did not rely solely on SemVer, `/v2` paths, or schema tags to promise compatibility.
- [ ] Documented **scope of guarantees** and unverified assumptions.

**Conclusion:** **Syntactic compatibility** helps both sides continue reading formats and structures properly, but is not enough to guarantee safe integration. **Semantic compatibility** protects the true meaning of fields, enums, units, and business invariants; **behavioral compatibility** protects what consumers observe when calling the API, handling errors, retrying, paginating, updating, or receiving events. A change is truly safe only when supported consumers still **read correctly, understand correctly, and act correctly** under both normal conditions and failures. Therefore, contract evolution must combine schema diffs, business examples, integration/fault tests, version matrices, and an expand–migrate–contract path — rather than merely bumping version numbers or keeping JSON valid.
