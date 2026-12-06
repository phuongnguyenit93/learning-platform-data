# Evaluating Changes from the Perspective of Each Consumer Type

## 1. Problem: one API change, many different compatibility outcomes

An e-commerce platform provides `GET /v1/orders/{orderId}` to multiple consumers: a web UI, a mobile app, a shipping partner, a Java SDK generated from OpenAPI, a nightly reporting job, and a webhook receiver.

Initially, the response looks like:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Host: api.example.net
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord-501",
  "status": "PAID",
  "totalAmount": 150000,
  "currency": "VND"
}
~~~

The API team adds two new fields:

~~~json
{
  "id": "ord-501",
  "status": "PAID",
  "totalAmount": 150000,
  "currency": "VND",
  "deliveryWindow": null,
  "fulfillmentMode": "COURIER"
}
~~~

From the server's perspective, this looks like an **additive-only** change that removes no old data. Yet the impact varies greatly:

- **Web client** only reads `id` and `status`, ignoring other fields: it may continue working.
- **Generated SDK** uses a parser configured to reject undeclared properties: it may fail to deserialize the response.
- **Batch ETL** uses a rigid schema and loads raw JSON into a tabular warehouse: it may hit schema evolution errors or column order/structure changes.
- **Old mobile app** has logic expecting `deliveryWindow` to always be an object if the field exists: adding a `null` value may crash it.
- **Shipping partner** treats `fulfillmentMode` as a closed enum and does not support the new value: it may halt processing.

Therefore, asking **"Is this change backward compatible?"** is insufficient without asking:

> **Compatible with whom, on which client version, on which operation, under what actual behavior and commitments?**

This lesson belongs to the chapter **"Contract Evolution, Versioning, and Compatibility"** of the **INTEGRATION_API_FUNDAMENTALS** module. The module aims to treat an API as a **communication contract between systems**: from request-response, HTTP, and data to errors, security, reliability, performance, and integration design choices.

### Learning objectives

After this lesson, you will be able to:

1. Classify **API consumer groups** and identify the constraints of each group.
2. Distinguish **wire compatibility, schema compatibility, behavioral compatibility, and operational compatibility**.
3. Evaluate impact across **requests, responses, errors, auth, pagination, caching, webhooks, and load levels**.
4. Explain why "adding an optional field" or "adding an enum value" is **not always safe**.
5. Build a **consumer impact matrix** and run contract tests aligned with real consumer behavior.
6. Plan rollouts, change communication, support for old clients, and deprecation.
7. Make well-founded decisions on **keeping a single version, adding negotiation capabilities, or creating a new version**.

## 2. First, know who is consuming the API

A public endpoint may be called by more types of clients than the development team expects. You should inventory **principal/client IDs, owners, runtimes, deployment methods, upgrade cycles, and the contracts they use**.

| Consumer type | Common characteristics | Key risks when the API changes |
| --- | --- | --- |
| **Web SPA / frontend** | Fairly fast deployment, flexible JS, though old code can run in stale tabs | UI depends on field names, caching, and state logic |
| **Mobile app** | Old versions remain on devices, long offline/cache lifetimes | Cannot force all users to update immediately |
| **OpenAPI-generated SDK** | Strongly typed, generated deserialization code | Unknown fields/enums, nullability, type changes cause failures |
| **B2B server-to-server partner** | Deploys on its own schedule, operated by another organization | Changes break workflows, retries, reconciliation, SLAs |
| **Script/batch/ETL** | Runs infrequently, often uses rigid schemas/CSVs | Failures surface only at month/day end, silent data loss |
| **Webhook receiver** | Receives provider-initiated POSTs with retries/replays | New event types, signatures, ordering, duplicates |
| **Gateway/proxy/CDN** | Inspects URIs, headers, cache keys, statuses | Route, header, or cache policy changes break requests |
| **Other internal systems** | May share a repo or have separate deploy cycles | Assuming "internal" means simultaneous upgrades |
| **Human-driven integration** | Low-code tools, spreadsheets, manual operational scripts | Changing field names, error messages, or formats disrupts workflows |

**These groups are common patterns, not laws.** A web app can run offline, and a B2B client can deploy daily. Assessment must rest on **verified reality**, not labels like "web" or "enterprise".

### 2.1. One consumer does not necessarily equal one organization

A single partner may operate:

- A service creating orders on a new version.
- A nightly reconciliation job running a very old SDK.
- A webhook receiver operated by a different team.
- An analytics dashboard copying data from access logs.

Asking a single representative "has the partner upgraded?" can miss other usage paths.

### 2.2. Clients absent from recent dashboards can still exist

A consumer calling the API once a month will not appear in the past week's logs. Some clients also use caching or operate seasonally. **Lack of recent traffic does not prove there is no remaining dependency.**

You must combine inventories, contracts, registries, sufficiently long telemetry windows, owner confirmations, and special business cycles.

## 3. An API contract is more than a list of JSON fields

A consumer can depend on many surfaces:

| Contract surface | Example | Observable impact |
| --- | --- | --- |
| **URI and method** | `GET /v1/orders/{id}` | Old client routes receive 404/405 |
| **Request schema** | `customerId`, `limit`, `If-Match` | Old requests fail with 400/422/428 |
| **Response schema** | `totalAmount`, `status` | Parser fails or UI misinterprets data |
| **Values and semantics** | `PAID` means payment recorded | Wrong business decision despite parsing |
| **HTTP status/error** | `409`, `429`, error code `RATE_LIMITED` | Wrong retry or alerting behavior |
| **Headers and caching** | `ETag`, `Cache-Control`, `Location` | Stale reads, lost updates, unnecessary load |
| **Auth/security** | OAuth scopes, audience, tenant | Previously valid clients denied or unauthorized data exposed |
| **Pagination/filter/sort** | `cursor`, record ordering | Jobs skip or double-read records |
| **Operational limits** | rate limits, payload size, timeouts | Previously succeeding batches overload |
| **Async/webhooks** | 202, operationId, event types, retries | Missed notifications, duplicate side effects |
| **Data precision** | money as minor-unit integer, UTC timestamps | Wrong monetary or date calculations |
| **Timing and consistency** | Read-after-write, snapshots, eventual consistency | Consumers see stale data or draw wrong conclusions |

An OpenAPI diff highlighting schema changes is very useful, but **cannot automatically detect hidden behavioral changes** such as "order filtering now returns only the last 90 days" or "webhooks are now sent before the read replica updates".

### 3.1. Wire compatibility vs behavioral compatibility

- **Wire compatibility:** messages can still be parsed using the old protocol/serialization.
- **Schema compatibility:** data matches the schema and validation used by the consumer.
- **Behavioral compatibility:** requests/responses preserve the meanings and side effects expected by the consumer.
- **Operational compatibility:** speed, load, limits, timing, and resilience remain within the range the consumer can operate under.

For example: `status` is still a string and JSON parses fine, but changing `PAID` from "payment confirmed" to "awaiting payment gateway" is a **behavioral breaking change** even though wire/schema did not change.

## 4. Compatibility always has a direction: new provider with old client or vice versa?

There are at least two scenarios:

1. **Provider upgrades first:** The server deploys the new contract while old clients keep sending requests and receiving responses.
2. **Consumer upgrades first:** A new client may start using a capability that the server has not yet deployed across all regions/instances.

In case (1), prioritize **backward compatibility of the provider toward existing consumers**. In case (2), consider **forward compatibility, feature detection, and coordinated rollout**.

~~~text
                    API provider version
                old                   new
Consumer old    baseline             must assess backward compatibility
Consumer new    may need fallback    intended target
~~~

### 4.1. Readers and writers may have different policies

- **Request:** consumer is **writer**, API is **reader**.
- **Response:** API is **writer**, consumer is **reader**.
- **Webhook:** API provider is **writer**, webhook receiver is **reader**.
- **Generated SDK models:** may both serialize requests and deserialize responses, with separate risks in each direction.

This explains why **adding a required field to a request** is completely different from **adding an optional field to a response**.

### 4.2. "Tolerant reader" has limits

A client that reads only needed fields and ignores unknown properties can tolerate additive response fields. However, it should not **ignore everything it does not understand** when dealing with security states, payment decisions, or critical enums.

Strictness should depend on **field semantics**: some fields can be ignored, while others require fail-safe/unknown-state handling.

## 5. Consumer impact matrix: a decision-making tool

Build a matrix of **each change × each consumer type**, not just a "breaking/non-breaking" label.

| Planned change | Flexible web | Old mobile | Strict typed SDK | B2B batch | Webhook receiver |
| --- | --- | --- | --- | --- | --- |
| Add optional field to response | Usually low | Depends on parser | Can be high | Depends on schema import | Depends on decoder |
| Add enum value `RETURNING` | Depends on UI state | May crash/misbranch | Often high risk | May misreport | May fail to process event |
| Require new request field | High if not sent yet | High | High | High | Not directly applicable |
| Change status 200 to 202 | High | High | High | High | Not applicable unless calling endpoint |
| Change cursor pagination | Medium/high | Medium | Depends on SDK | High if ETL pages through | Usually indirect |
| Increase OAuth scope requirement | High if not granted yet | High | High | High | Depends on fetch-on-event step |
| Add webhook event type | Not direct | Not direct | Depends on consumer | Not direct | Depends on dispatcher |
| Lower rate limit | Depends on request rate | Depends on sync | Depends on retries | High during peak batch | May affect replays |

The table is an **assessment prompt**, not test results. A "usually low" cell only means lower testing priority in a typical context, **not a guarantee of compatibility**.

### 5.1. Record conclusions with evidence

Each cell should list:

- Consumer and **deployed version**.
- Contract/endpoint used.
- Verified behavior: parser, unknown fields, null/defaults, retries...
- Impact scenario, frequency, and criticality.
- Proving tests or telemetry.
- Compatibility/migration plan.
- Confirming owner.
- Conclusion confidence: verified, likely, unknown.

**Unknown must never be treated as compatible by default.**

## 6. Adding fields to responses: "additive" does not mean "absolutely safe"

The provider adds `deliveryWindow` to the response:

~~~json
{
  "id": "ord-501",
  "status": "PAID",
  "deliveryWindow": {
    "start": "2026-12-01T08:00:00Z",
    "end": "2026-12-01T10:00:00Z"
  }
}
~~~

A flexible client:

~~~javascript
function orderLabel(order) {
  return order.id + ": " + order.status;
}
~~~

does not depend on `deliveryWindow`, so it can keep working as before.

However, a consumer validating the exact list of fields:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["id", "status"],
  "properties": {
    "id": { "type": "string" },
    "status": { "type": "string" }
  }
}
~~~

may **reject** the new field. Many generated SDKs ignore unknown fields by default, while others or strict parser configs fail; you must test the real SDK version.

### 6.1. What if the added field collides with a custom extension?

A consumer may store internal metadata named `deliveryWindow` when transforming responses. Adding a field with the same name but different meaning can cause a **collision** even without breaking the old JSON schema.

### 6.2. Expanding schema while changing size/performance

Adding a large `items` array to every response can increase bandwidth, memory, and parsing cost. A mobile client on constrained networks/devices can be impacted even if it allows unknown fields.

### 6.3. Risk mitigation measures

- Keep default responses compact and add fields via opt-in `fields`/`include` when appropriate.
- Test actual parsers of key clients.
- Check strict schemas and downstream pipelines.
- Do not use additive fields to mask a semantic change.
- Evaluate performance and privacy impact before returning new fields.

## 7. Requests: adding a required field usually breaks existing clients

Suppose the old order creation request is:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [{ "sku": "SKU-501", "quantity": 1 }]
}
~~~

The new server suddenly requires `salesChannel`:

~~~json
{
  "externalOrderId": "partner-a-781",
  "salesChannel": "PARTNER",
  "items": [{ "sku": "SKU-501", "quantity": 1 }]
}
~~~

Old clients still send the previous payload, receiving 422/400 for an operation that used to work.

### 7.1. Lower-risk evolution paths

Some options:

1. **Keep it optional** with a semantically clear default.
2. Infer the value from **authenticated client configuration** if safe and permitted by the contract.
3. Open a new opt-in endpoint/version/feature before enforcing it.
4. Announce migration, measure usage, and enable the new rule only after old clients upgrade.
5. If the new value involves safety or compliance, establish an **enforcement plan and time-bound exceptions** rather than silently applying a risky default.

### 7.2. Optional in OpenAPI does not mean the server can guess arbitrarily

`required: false` only states the key is not required in the request per schema. It **does not automatically define** the meaning of field absence, null, empty string, or business defaults. These must be documented.

### 7.3. Tightening request strictness can break unofficial clients

Changing the server from "ignore unknown properties" to `additionalProperties: false` may start rejecting payloads from consumers sending extra fields, even if the public schema did not change. You need a **policy for out-of-contract input** and remediation; do not treat buggy usage as an eternal promise, nor ignore the risk of disruption.

## 8. Absent, null, empty, and default: different across consumers

These payloads are not equivalent:

~~~json
{}
~~~

~~~json
{ "deliveryNote": null }
~~~

~~~json
{ "deliveryNote": "" }
~~~

~~~json
{ "deliveryNote": "Call before delivery" }
~~~

Consumers may handle them as:

- **Absent:** unknown / field not sent / unchanged when using an appropriate patch.
- **Null:** no value, or a delete instruction in some patch formats.
- **Empty string:** an empty string value with its own meaning.
- **Non-empty:** actual data.

### 8.1. Response changing from absent to null

A typed SDK defining `deliveryNote?: string` may not accept `null` if the runtime parser distinguishes `undefined` and `null`. Another client treats null as an absent field. **This is a real risk of "just returning null as well".**

### 8.2. Nullable does not mean optional

In JSON Schema/OpenAPI 3.1, a schema allows `null` when defined with an appropriate type, for example:

~~~yaml
type: object
properties:
  deliveryNote:
    type: [string, "null"]
required:
  - deliveryNote
~~~

Here, the field is **required to be present** but can hold `null`. Only when removed from `required` is it allowed to be **absent** per schema.

### 8.3. PATCH has its own semantics

In JSON Merge Patch, `"deliveryNote": null` denotes **removing the member** per the RFC 7386 algorithm, not necessarily "setting the field to null" in all cases. In JSON Patch, `remove` and `replace` operations express different intents. Changing the patch media type is a significant contract change for consumers.

### 8.4. Defaults can break business logic

Changing the default of `includeArchived=false` to `true` can inflate data, leak access, or skew reports even when the request schema stays unchanged. **Defaults are part of the behavior contract.**

## 9. New enums: special risk for typed consumers and state machines

Initial order statuses:

~~~yaml
status:
  type: string
  enum: [DRAFT, PAID, SHIPPED, CANCELLED]
~~~

Provider adds `RETURNING`:

~~~yaml
status:
  type: string
  enum: [DRAFT, PAID, SHIPPED, RETURNING, CANCELLED]
~~~

This is generally an **output value-set expansion**, yet not compatible by default.

### 9.1. Client switch without an unknown branch

~~~typescript
function renderStatus(status: "DRAFT" | "PAID" | "SHIPPED" | "CANCELLED"): string {
  switch (status) {
    case "DRAFT": return "Draft";
    case "PAID": return "Paid";
    case "SHIPPED": return "Handed to carrier";
    case "CANCELLED": return "Cancelled";
  }
}
~~~

At JS runtime, the `RETURNING` value arriving from the network is **not automatically blocked by TypeScript types**. The function may return `undefined`, breaking the UI. Another SDK may throw a deserialization error.

### 9.2. Fallbacks must be safe for security and business logic

A consumer can handle unrecognized statuses with:

~~~typescript
function renderStatusSafe(status: string): string {
  switch (status) {
    case "DRAFT": return "Draft";
    case "PAID": return "Paid";
    case "SHIPPED": return "In transit";
    case "CANCELLED": return "Cancelled";
    default: return "Unsupported status";
  }
}
~~~

However, **an unknown status must never be treated as SHIPPED/PAID**, especially when it governs shipping, charging, or inventory release.

### 9.3. Separating request and response enums

- **Response enum:** a new server may emit a new value that breaks an old reader.
- **Request enum:** a new server accepting an additional value does not necessarily break old clients; however, a new client sending that value to an **old server** may receive 422.

Rollout must consider **data direction and each side's version**, rather than calling enums generically "additive".

## 10. Changing types, formats, units, and precision

Some changes look harmless in JSON yet corrupt data:

| Change | Potentially affected consumers |
| --- | --- |
| `totalAmount` integer → decimal | Integer-based SDKs, rounding logic, reports |
| Integer → string | Typed parsers, data comparison/sorting |
| Cent/smallest-unit → major currency unit | All monetary math, reconciliation |
| `timestamp` UTC → local time without offset | Mobile, batches, delivery schedules |
| ISO 8601 string → Unix epoch number | Serializers, UI, ETL |
| `id` numeric → opaque string | DB schemas, URL construction, SDKs |
| `boolean` → string `"true"` | Deserialization and conditional logic |
| Array of objects → object map | Batch parsers, code-generated models |
| Enum casing changes | Branching and validation |
| Number exceeding JavaScript safe integer | Web JS loses precision |

### 10.1. Money example

~~~json
{
  "totalAmount": 150000,
  "currency": "VND"
}
~~~

If tomorrow `150000` changes meaning from **VND** to **smaller subunits** while keeping the same field name, clients cannot infer this on their own. You should **explicitly define the unit** in the contract and consider a new descriptive field like `totalMinorUnits` when evolving. Do not change representation silently.

### 10.2. Timestamp example

~~~json
{ "createdAt": "2026-11-27T10:15:00Z" }
~~~

differs from:

~~~json
{ "createdAt": "2026-11-27T10:15:00" }
~~~

The second string lacks an offset. A client may interpret it in local time, causing drift. **Syntactically valid formatting does not guarantee the same temporal semantics.**

### 10.3. Precision and nullability changes

Increasing decimal precision or exceeding `int32` bounds can cause overflow. Expanding the value range in responses is a change requiring **boundary value** testing, not just JSON shape tests.

## 11. HTTP statuses and error contracts are consumer interfaces

Clients often rely on status codes to retry:

~~~text
if status == 409:
    refetchAndResolveConflict()
else if status == 429:
    waitRetryAfter()
else if status >= 500:
    retryIfSafe()
~~~

If the provider changes `409 Conflict` (business state) to `503 Service Unavailable` for the same scenario without proper cause, clients may **infinitely retry an operation that cannot succeed**, increasing load and side effects.

### 11.1. Changes that require evaluation

- Changing from **201 Created** to **202 Accepted**: clients must wait for a job and cannot assume the final resource exists.
- Changing **404** to **403**: may leak signals about resource existence and change UI handling.
- Changing **409** to **412**: SDKs may have to handle preconditions, fetch a new ETag, and merge.
- Adding **429**: clients must understand Retry-After, backoff, and quotas, avoiding retry storms.
- Switching error bodies from `{"error":"..." }` to **Problem Details** `application/problem+json`: parsers and code-based branching may break.
- Changing `error.code` or turning stable codes into free-form messages: automation may branch wrongly.
- Dropping `Retry-After` on 503/429: clients may lose recovery guidance.

### 11.2. Even an "error standardization" change can be breaking

Before:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{ "error": "OUT_OF_STOCK" }
~~~

After:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.net/problems/out-of-stock",
  "title": "Insufficient stock",
  "status": 409,
  "code": "OUT_OF_STOCK"
}
~~~

The latter may express the error better, but **old clients only reading `error` under 400 will not understand it**. A compatibility plan, legacy parser support, or versioned migration is needed.

### 11.3. Retries do not depend solely on status codes

Even 503/504 or a timeout does not prove a POST operation's side effects did not commit. B2B payment/ordering consumers need idempotency and reconciliation, especially if the provider changes timeouts or retry semantics.

## 12. Authentication, authorization, and data permissions are contract changes

Security changes may be necessary, yet must not be evaluated as pure schema changes.

| Change | Consumer risk | Implementation decision |
| --- | --- | --- |
| Require new OAuth scope | Old tokens lack scope | Pre-announce, re-provision permissions |
| Change token audience/issuer | SDK or service-to-service calls fail | Credential migration, verify auth flow |
| Retire old API keys | Scripts/batches cannot call | Transition window, mitigate key risk |
| Add field-level authorization | Some responses omit previously present fields | Test per role/tenant and privacy |
| Restrict cross-tenant queries | Clients relying on bug get blocked | Fix integrations, do not retain vulnerability |
| Change access token lifetime | Old SDK refresh logic fails | Test refresh/retry, clock skew |
| Tighten cache policy on private data | Offline/edge client caching changes | Assess performance and functionality |

### 12.1. Compatibility must not trade off security

If an API accidentally returned another tenant's data, **maintaining the vulnerability cannot be treated as a backward-compatibility obligation**. Fix the security issue while planning notifications, guiding clients to valid endpoints/permissions, and monitoring impact.

### 12.2. Distinguish authorization requirements from data changes

A consumer may still authenticate successfully while responses strip certain fields due to a new policy. Tests checking only status 200 will **fail to detect content differences by role**.

## 13. Pagination, filtering, ordering, and consistency

Lists are sensitive points for many batches and sync partners.

Initially:

~~~http
GET /v1/orders?limit=50&offset=0&sort=createdAt HTTP/1.1
Authorization: Bearer <access-token>
~~~

The provider switches to cursors:

~~~http
GET /v1/orders?limit=50&cursor=eyJ... HTTP/1.1
Authorization: Bearer <access-token>
~~~

Removing `offset` without migration support stops old clients from paging through lists. Even when keeping `offset`, changing the default ordering can cause **missing records or duplicate reads** when data changes between pages.

### 13.1. Commonly relied-upon commitments

- **Default limit** and maximum limit.
- **Default sort**, stable secondary key when records share timestamps.
- **Filter application**: OR vs AND, case sensitivity, nulls.
- **Meaning of totalCount/hasNext**: before or after authorization, exact or approximate.
- **Cursor lifetime**, opaque format, binding to filters and tenant.
- **Consistency**: snapshot, eventual, read-your-writes, mutations during pagination.
- **Deleted/archived records**: whether they appear in lists.
- **Data time window**: default last 30 days or full history.

### 13.2. Opaque cursors are not fields for clients to decode

Clients should not parse and modify server-issued cursors, yet if many consumers already do so, **changing cursor formats can cause real incidents**. Distinguish *out-of-contract behavior* from *impact to manage during rollout*. Guide clients toward treating cursors as opaque strings.

### 13.3. Batch and ETL differ from UI in risk

A UI missing one item on page two may be hard to notice at first yet quickly reported by a user. An ETL missing a thousand orders can skew monthly reports or financial reconciliation and go undetected for a long time. **The same pagination change carries different severity depending on the consumer.**

## 14. URIs, methods, headers, and caching also affect compatibility

### 14.1. Changing URI or method

Replacing `GET /v1/orders/{id}` with `POST /v1/orders/lookup` may make sense for sensitive or complex queries, yet it is an **interface change**: clients, proxy caches, firewall rules, SDK methods, and monitoring all need updating.

### 14.2. Changing ETag / If-Match

If an update API previously did not require a precondition and now enforces `If-Match`, old clients may receive **428 Precondition Required**. This may be necessary to prevent lost updates, but requires publishing how to GET ETags, updating SDKs, and handling **412 Precondition Failed**.

### 14.3. Changing cache policies

- Switching a response from `public, max-age=300` to `private, no-store` can increase load and break offline app caching.
- Conversely, caching private data by mistake can leak user information.
- Changing `Vary` or cache key formats can affect CDNs and proxies.
- Consumers may depend on `ETag`/conditional GET `If-None-Match` to save bandwidth.

### 14.4. Changing Content-Type or charset

Switching an API from JSON to CBOR or changing `application/json` to another media type can break parsers. Even if the body looks like JSON, SDKs/intermediaries may branch on Content-Type. Use proper content negotiation or versioning.

## 15. Webhooks and event consumers have their own timeline

A provider may replace webhook `order.paid` with `order.payment_confirmed`, add payload fields, or increase retry counts. These changes do not directly affect GET clients, yet can break **webhook receivers**:

- Old dispatchers only subscribed to `order.paid` ignore the new event.
- Receivers parse closed enums and throw on new types.
- Event payloads change from snapshot to delta without consumer awareness.
- More retries expose **missing deduplication by eventId**.
- Out-of-order deliveries overwrite newer state with older state.
- Changing the HMAC signature scheme causes all events to fail with 401.
- Callback expectations shift from `2xx` ack to requiring exact `204`, triggering unintended retries.
- Changing retry horizon/retention loses replay opportunities.

### 15.1. Adding a new event is not the same as replacing an old event

**Adding `order.returning`** in an opt-in subscription can be relatively safe if receivers ignore unknown events per contract. However, **renaming `order.paid` and stopping emission of the old name** breaks receivers that only understand the old name.

### 15.2. Reversed data direction

With webhooks, **the provider is the writer and the consumer is the reader**. Evaluating response schema compatibility for GET is necessary, but **insufficient** for evaluating webhooks. Webhooks are often handled by entirely different teams/SDKs.

### 15.3. Event version model

~~~json
{
  "id": "evt-901",
  "type": "order.returning",
  "schemaVersion": "2.0",
  "subject": "ord-501",
  "time": "2026-11-27T02:02:00Z",
  "data": {
    "orderId": "ord-501",
    "aggregateVersion": 9,
    "status": "RETURNING"
  }
}
~~~

This is an **illustrative event envelope**, which does not automatically make the JSON compliant with CloudEvents. When adopting an event standard, follow its actual specification.

### 15.4. Retention, replay, and deprecation must be synchronized

A provider may retain old events for 30 days for replay while a new consumer only understands v2 events. If the system supports long-term replay, you must know whether **historical event formats** change and whether receivers can accept both formats during transition.

## 16. Operational compatibility: integrations can break without schema changes

Operational changes are often hard to detect via OpenAPI:

| Change | Risk | Sensitive consumers |
| --- | --- | --- |
| Reduce rate limit 1000 → 100 req/min | 429s, growing backlog | Batch/ETL, retrying SDKs |
| Increase p99 latency | Read timeouts, retry storms | B2B, weak-network web/mobile |
| Shorten export result retention 7 → 1 day | Batches fail to download in time | Periodic ETL |
| Change reads from strong to eventual consistency | GET after POST misses new data | Reconciliation, payment workflows |
| Reduce max page size 500 → 50 | More requests, longer job runs | Bulk sync |
| Shorten cursor or signed URL TTL | Files expire mid-download, pagination errors | Offline mobile, batches |
| Drop old TLS support | Old client runtimes cannot connect | Legacy B2B |
| Change job deadlines | Previously succeeding tasks become FAILED | Large reports |
| Increase webhook retries | More duplicate deliveries | Non-idempotent receivers |
| Enable short timeouts for mutations | Indeterminate outcomes | Order placement and payments |

### 16.1. Performance is part of consumer expectations

A client setting a 4-second timeout based on historical 1-second p99 latency may fail en masse when the provider changes algorithms and p99 rises to 8 seconds, even with unchanged responses. **A performance regression can be a compatibility regression.**

### 16.2. Quotas have multiple dimensions

Rates, quotas, concurrency, request body size, query cost, batch element counts, webhook retries, and regional availability can all be part of the operational contract. When changing them, announce ahead, measure by client class, and provide a migration window where appropriate.

### 16.3. SLOs/SLAs cannot be inferred from status 200

A request that eventually returns 200 after 90 seconds may have timed out in the SDK at second 10. Compatibility must be viewed along the **consumer's actual execution path**, not just manual backend test results.

## 17. Discovering real consumers before assessing impact

Assessments are accurate only when you know **who uses which operations**, rather than guessing "probably nobody calls this anymore".

### 17.1. Sources of evidence

- **API gateway telemetry**: endpoints, client IDs, statuses, API versions, call times, response sizes, and latencies.
- **Credential/tenant registry**: which applications hold permissions, who owns them, and expiration dates.
- **SDK/package telemetry** (where lawful and permitted): SDK version or self-reported `User-Agent`, combined with other data.
- **Consumer contract tests** submitted and maintained by consumers.
- **Webhook subscriptions**: callback URLs, subscribed event types, payload versions, and delivery statuses.
- **Batch schedule/ETL catalog**: month-end tasks, reconciliation schedules, retries, and report export points.
- **Support tickets, runbooks, and partner upgrade schedules**.
- **Owner reports**: confirmation that clients are not deleted or seasonally paused.

**Telemetry is not absolute truth.** `User-Agent` can be omitted/spoofed, one API key may be shared by multiple programs, and rarely called endpoints may not appear in a short observation window.

### 17.2. Inventory by usage path, not just app name

| Consumer ID | Owner | Operation | SDK version | Frequency | Criticality |
| --- | --- | --- | --- | --- | --- |
| `partner-a-order-sync` | Partner A | POST orders, GET status | Java SDK 2.x | Daily | High |
| `partner-a-monthly-etl` | Partner A data team | GET orders collection | Old Python script | Month-end | Very high |
| `mobile-app-legacy` | App team | GET order details | App 3.x | Continuous | Medium/high |
| `warehouse-webhook` | Warehouse team | Receive `order.paid` | Custom receiver | Event-driven | Very high |
| `admin-console` | Internal | PATCH orders | New web | Continuous | High |

This data is illustrative only. A single consumer may appear on multiple rows because it uses several operations with different sensitivities.

### 17.3. Observation coverage and blind spots

If the observation window is shorter than the longest usage cycle, concluding "no remaining traffic" can be wrong. For annual/quarterly reporting endpoints, observe over a long enough period or get owner confirmation.

Some B2B contracts may remain active even without requests for six months. **Retiring support must consider both contracts and business needs**, not request counts alone.

## 18. Scoring impact by consumer and recoverability

Not all failures carry the same priority. A miscolored UI field differs from double-charging payments or dropping orders in a batch.

### 18.1. Four useful axes

1. **Likelihood:** Does the consumer actually use the changed field/operation? Is there test evidence?
2. **Severity of consequence:** UI glitch, outage, data loss, duplicate transaction, permission leak, or financial error?
3. **Detectability:** Are there alerts/contract tests, or does the bug only surface after monthly reconciliation?
4. **Recoverability:** Can the client deploy quickly, use a fallback, retry safely, or require an app store release?

A recording table:

| Consumer | Change | Impact | Evidence | Risk mitigation |
| --- | --- | --- | --- | --- |
| Current web | Add response field | Conditionally low | Decoder tests | Canary and error metrics |
| Mobile 3.x | Enum RETURNING | High | App switch lacks default branch | Do not emit new value before fallback exists |
| Java SDK 2.x | Unknown field | Unknown | Parser setting unchecked | Run contract tests with SDK 2.x |
| Month-end ETL | Default sort changed | Very high | Cursor/checkpoint depends on order | Keep old sort or migrate properly |
| Warehouse | Event type renamed | Very high | Receiver subscribes only to old name | Dual-emit during transition with deduplication |

**Do not add up risk scores and treat the sum as exact science.** The matrix helps prioritize investigation and sign-offs, not replace testing and owner accountability.

### 18.2. "Silent" changes can be worse than 500s

A parser failure returning 500 is easy to spot. A change causing an ETL to **silently miss 5% of orders** while still returning 200 can cause greater damage. Evaluation must check **correctness of final outcomes**, not just availability.

### 18.3. Define acceptance criteria by business domain

For a public catalog query API, temporarily displaying "Unknown status" in the UI may be acceptable. For a payment confirmation API, **you must never guess an unknown status as PAID** just to keep the UI running.

## 19. Consumer-driven contract testing: verifying what each consumer truly needs

**Consumer-driven contract (CDC)** testing lets consumers describe the requests, responses, and interactions they expect, which are then used to verify the provider. It raises compatibility quality, though it **does not replace full integration/e2e tests**.

### 19.1. Consumer expectation example

One client only needs:

~~~json
{
  "id": "ord-501",
  "status": "PAID",
  "totalAmount": 150000
}
~~~

It can declare that:

- `id` must be a non-empty string.
- `status` is handled under a policy with a fallback.
- `totalAmount` is a non-negative integer in VND.
- Other fields **are ignored** if they do not alter semantics.

Another consumer may require stricter guarantees:

~~~text
When GET /v1/orders/ord-501:
  - HTTP status 200
  - Content-Type application/json
  - status ∈ {PAID, SHIPPED, CANCELLED}
  - totalAmount is an integer within safe bounds
  - GET must have read-after-write consistency per contract
~~~

The second expectation will fail when the server starts returning `RETURNING`; this signals the need to **extend the consumer or keep compatible behavior**, not simply delete the test.

### 19.2. What should be tested?

- **Happy paths** and rare states.
- Null, absent, empty, unknown fields, and unknown enum values.
- 4xx/5xx, error schemas, retry headers.
- Pagination boundaries, empty lists, large values, and Unicode.
- Role-based and tenant-based authorization.
- 202/FAILED jobs, duplicate/out-of-order webhooks.
- Concurrency, idempotency, and timeout conditions.
- Latency, payload size, quotas, and load impact.

### 19.3. Contract tests need deployed consumer versions

Testing against the **latest SDK** does not prove old mobile apps work. You need test suites matching versions that are **actually still supported or critically used**.

### 19.4. Tests only cover declared behavior

If a consumer contract does not check error codes, the provider can change an error and break the client while CI stays green. CDC is a tool to **capture expectations and turn them into tests**, not absolute proof of every undocumented behavior.

## 20. Combining OpenAPI diff, real tests, and canary rollouts

An evaluation workflow can have four layers:

~~~mermaid
flowchart TD
    A["Proposed change"] --> B["OpenAPI and schema diff"]
    B --> C["Cross-check consumer inventory/impact matrix"]
    C --> D["Run consumer contract + integration tests"]
    D --> E{"Unresolved regressions?"}
    E -->|"Yes"| F["Design compatibility or migration"]
    F --> D
    E -->|"No"| G["Canary/opt-in by client"]
    G --> H["Observe 4xx, parse errors, latency, and business outcomes"]
    H --> I{"Actual impact detected?"}
    I -->|"Yes"| J["Rollback/disable feature and remediate"]
    I -->|"No"| K["Expand rollout, update contract"]
~~~

### 20.1. What can static diffs detect?

- Added/removed/retyped/required/nullable fields.
- Enum values.
- Documented paths/methods/parameters/statuses.
- Security schemes/scopes and media types.
- Certain schema/request/response breaking changes.

It **cannot automatically prove** that consumers handle new values, or that latency/semantics stayed unchanged. A tool may label a change "non-breaking" using generic rules while knowing nothing about a partner's strict decoder or state machine.

### 20.2. Real tests must instantiate clients with real configs

A technical test example:

~~~typescript
type OldOrder = {
  id: string;
  status: "DRAFT" | "PAID" | "SHIPPED" | "CANCELLED";
};

function renderOldClient(order: OldOrder): string {
  switch (order.status) {
    case "DRAFT": return "Draft";
    case "PAID": return "Paid";
    case "SHIPPED": return "In transit";
    case "CANCELLED": return "Cancelled";
  }
}

const eventFromNewProvider = {
  id: "ord-501",
  status: "RETURNING"
};

// Runtime JSON is not automatically protected by TypeScript types.
// Must apply decoder validation + unknown-state policy before calling render.
~~~

A test relying only on compile-time TypeScript misses runtime data outside the union.

### 20.3. Canary by consumer rather than random traffic splitting alone

A 1% overall traffic canary may miss a month-end batch or critical webhook receiver. Design canaries by **usage path and consumer type**, including rare requests and critical operations, with proper opt-in/feature flag mechanisms.

### 20.4. Measuring only HTTP 2xx is not enough

Monitor:

- 400/401/403/409/412/422/429/5xx rates.
- SDK deserialization errors.
- Retry volume, timeouts, p95/p99 latency.
- Pagination duplicates/missing items.
- Job creation and completion rates.
- Webhook deliveries, DLQ, consumer lag.
- Business outcomes: confirmed orders, reconciled payments, complete batch datasets.

## 21. Counterexample testing: do not test only "cooperative" consumers

Changes are often declared safe after testing only recently upgraded clients. Intentionally exercise cases violating provider assumptions:

| Scenario | Goal |
| --- | --- |
| Parser rejects unknown property | Detect additive field breakage |
| Closed enum without default | Detect new status causing crashes/wrong branches |
| Absent instead of null | Check nullability/optional handling |
| Timestamp without offset or DST edge | Catch time logic bugs |
| ID > JavaScript safe integer | Catch precision loss |
| List GET with concurrent inserts/deletes | Catch skipped/duplicate reads |
| POST committed but response timed out | Catch retries creating duplicate side effects |
| 202 instead of 201 | Check whether client polls status |
| 429 with Retry-After | Check client backoff and deadlines |
| Auth scope changed | Verify old/new token provisioning |
| Valid tenant user with unauthorized field | Catch missing field-level authorization |
| Webhook new event | Check fail-safe handling of unknown events |
| Duplicate/out-of-order webhooks | Check receiver dedup/versioning |
| SDK 2.x vs SDK 3.x | Verify support for all deployed versions |
| Offline batch after 30 days | Check long-lived cursor/retention/replay |
| CDN caches old version | Prevent stale reads or cross-partition leaks |

### 21.1. Consumer simulators must mirror real consumption

If production SDKs use Jackson/Gson/System.Text.Json with strict options, tests should use the same parser/config. A mock HTTP test checking only status 200 will miss deserialization failures in real clients.

### 21.2. Avoid using real production data in tests

Generate synthetic boundary data; do not put access tokens, real customer records, or live transactions into logs/test fixtures. Consumer privacy and test environments are also part of API change management.

## 22. Rollout strategy: expand first, migrate, then contract

A common strategy is **expand–migrate–contract**:

~~~text
Phase A: Expand
  Server supports old contract + opt-in new capability

Phase B: Migrate
  Consumers are notified, upgrade SDKs, update behavior, with tests/telemetry

Phase C: Contract
  Remove old behavior when support obligations end and evidence is sufficient
~~~

### 22.1. Expand

- Add opt-in endpoints or parameters while keeping old default behavior.
- Emit new event types per versioned subscriptions.
- Return new fields via `include` if needed instead of forcing them on old consumers immediately.
- Prepare the server to accept both old and new request formats for a limited window.
- Use tenant/client feature flags for controlled rollout.

### 22.2. Migrate

- Provide before/after docs, payload examples, and per-SDK guides.
- Partners can deploy and verify versions.
- Monitor traffic from old clients, errors, and business outcomes.
- Maintain a rollback mechanism to disable new capabilities if regressions arise.
- Check infrequently active clients across business cycles.

### 22.3. Contract

- End support for old interfaces per policy/deprecation window.
- Update error/status contracts once clients have migrated or enforcement is required.
- Stop emitting old events once receivers confirm support for the new ones.
- Remove compatibility code based on evidence rather than guesswork schedules.

**Never maintain two meanings for the same field indefinitely**, as ambiguity and maintenance costs grow. Equally, do not cut off old behavior abruptly just because new code is deployed.

### 22.4. Dual-write/dual-event also carries risks

If both `order.paid` and `order.payment_confirmed` are emitted for the same occurrence, a receiver subscribed to both may **execute side effects twice**. You need event identity/correlation, versioned subscriptions, or clear mapping to prevent duplicate business actions.

## 23. When is a new API version needed?

**Versioning** is a contract management tool, not the sole condition for compatibility. A "major/minor/patch" label in a code repository does not automatically guarantee how clients behave.

### 23.1. Three common options

| Option | Example | Appropriate when |
| --- | --- | --- |
| **Keep version, compatible change** | Add opt-in optional projection | Old consumers are unaffected |
| **Feature negotiation/capability flag** | `Prefer` or published parameter to opt into new mode | Gradual rollout without multiplying endpoints |
| **New API version** | `/v2/orders`, versioned media type | Major semantics/schema change cannot safely keep old defaults |

Versions can live in the path, header, or media type depending on architecture. **Do not assume a single universal versioning method** fits every product.

### 23.2. Does adding a field require bumping major?

Not answerable by a blanket rule. If all consumers support optional fields, it can be a compatible change within the same version. If critical consumers use strict parsers or the field alters business semantics, you need another solution: opt-in, legacy parser support, coordinated rollout, or versioning.

### 23.3. Urgent security changes may not wait for normal migration

A vulnerability permitting unauthorized access must not be preserved simply because old clients expect it. Immediate blocking may be needed, followed by helping consumers move to legitimate access; impact communication must still be clear.

### 23.4. Version numbers do not fix semantic ambiguity

If `v2` still uses `totalAmount` without publishing the unit, new clients can still misinterpret it. An API version must come with accurately documented **schemas, data rules, errors, auth, retries, and behavior**.

## 24. Deprecation, Sunset, and end-of-support planning

When retiring an operation or behavior, distinguish:

- **Deprecated:** the provider discourages use and announces a transition plan; **not yet shut down**.
- **Sunset:** the expected time when the resource/version or capability stops being provided per policy.
- **Removal:** the old interface is actually no longer supported or the endpoint transitions per contract.

### 24.1. Multi-channel communication

- Changelog and migration guide.
- Email/portal notices to each consumer's owner.
- Dedicated dashboard showing active client versions.
- Deprecation/sunset response headers when appropriate.
- OpenAPI/SDK docs and sandbox environment testing.
- Reminders before deadlines and support for partners with slow deployment cycles.

An HTTP header alone does not guarantee that the owner of a month-end batch job saw the notice.

### 24.2. Example notice in response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Sunset: Sat, 01 Jan 2028 00:00:00 GMT
Link: <https://docs.example.net/migrations/orders-v2>; rel="deprecation"

{
  "id": "ord-501",
  "status": "PAID"
}
~~~

This is a **syntax illustration**. `Deprecation` uses an RFC 9745 structured field date, and `Sunset` uses an RFC 8594 HTTP-date. Both milestones must be aligned in actual policy; the timestamps/dates shown are not a specific release schedule. Headers can be ignored by clients/intermediaries, so do not use them as the sole notification method.

### 24.3. Minimum contents of a migration guide

| Topic | Question to answer |
| --- | --- |
| What is changing? | Specific operation/field/event/status/semantics |
| Who is affected? | Which SDKs, mobile apps, batches, B2B clients, webhook subscriptions |
| Why change? | Business, reliability, security, or performance reason |
| What must be done? | Before/after code samples, new schemas |
| Deadlines? | Opt-in, mandatory, sunset, and rollback windows |
| How to self-verify? | Contract tests, sandbox, versioned endpoints |
| What if errors happen? | Support, error codes, rollback/reconciliation mechanisms |

### 24.4. Support obligations vary by contract

Internal consumers can coordinate fast releases, whereas external partners or mobile apps require longer legacy support windows. Versioning policies should reflect **realistic upgrade timelines**, not provider wishful thinking.

## 25. Mobile apps, offline clients, and old SDKs: the long-tail version challenge

### 25.1. Mobile apps have a long "version tail"

Publishing a new app version to an app store does not mean all devices run it. Users may:

- Disable automatic updates.
- Stay in weak-network/offline environments for long periods.
- Use older devices unsupported by the latest release.
- Reopen an old app after weeks and sync a batch of queued actions.
- Retain cached tokens and locally stored data in the old schema.

Changing required request fields or deleting endpoints can leave old apps **unable to submit data**, even after the new version ships.

### 25.2. Capability negotiation

If clients can send a published capability identifier:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
X-Client-Capabilities: order-status-v2
~~~

The server can choose representations/behaviors per contract. This is an **illustrative custom header**, not a standard HTTP header; adopting this pattern requires defining security, cache partitioning, version support, and protection against client spoofing.

### 25.3. Do not check only the client version label

A client self-reporting `X-App-Version: 4.0` may not actually support that feature. **Never use self-reported headers to grant extra permissions or bypass security checks.** Feature negotiation aids compatibility, not authorization.

### 25.4. Generated SDKs need library and runtime testing

A schema diff can produce:

- Renamed SDK methods or altered signatures.
- `string?` becoming `string`, causing compile errors.
- Enum union changes triggering exhaustive-switch errors.
- Changed generic types and serialization settings.
- Changed HTTP client retry/deadline defaults.

New SDK releases should include a **changelog and migration guide**, and providers must remember many consumers still run older SDK binaries.

## 26. End-to-end scenario: extending a shipping API for partners

Platform A provides `GET /v1/shipments/{id}`, `POST /v1/shipments`, and webhook `shipment.updated` to multiple consumers.

### 26.1. Current contract

~~~http
GET /v1/shipments/shp-501 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "shipmentId": "shp-501",
  "status": "IN_TRANSIT",
  "eta": "2026-12-01T12:00:00Z"
}
~~~

Consumers:

- **Client M:** mobile 3.x displaying shipping status.
- **Client J:** warehouse partner's Java SDK 2.x, strict enum decoding.
- **Client D:** month-end batch ETL storing shipment statuses in an analytics table.
- **Client W:** webhook receiver opening support tickets on delivery failure.

The provider plans to:

1. Add a `deliveryWindow` field.
2. Add a `RETURNING` status.
3. Switch some shipment creations to **202 + operation ID** when slow processing is needed.
4. Emit webhook `shipment.returning` on returns.

### 26.2. Evaluating each change

| Change | Client M | Client J | Client D | Client W |
| --- | --- | --- | --- | --- |
| Add `deliveryWindow` | Likely ignored | Is parser strict? | Does ETL schema add column? | Indirect unless event changes |
| Enum `RETURNING` | UI needs fallback | May fail parsing | Dimension mapping needs update | Does receiver handle new event logic? |
| POST sometimes returns 202 | App must poll job | SDK expecting 201 may fail | May not call POST | Indirect |
| Webhook `shipment.returning` | Indirect | Indirect | Affected if ETL consumes events | Needs new subscription/handler |

**Never summarize this as "all additive, safe".** The biggest risks are SDK J failing on RETURNING, client M misinterpreting the status, and shipment creation being treated as complete before the job finishes.

### 26.3. Safe expansion plan

**Phase 1:** Provider adds `deliveryWindow` as opt-in or verifies key consumer parsers accept the field; keeps old semantics intact.

**Phase 2:** SDK J adds `UNKNOWN` handling and `RETURNING`; mobile M updates UI with a safe fallback; ETL D updates dimensions/schemas.

**Phase 3:** Introduce a capability for clients to opt into async mode or a clearly named new endpoint. Clients expecting 201 retain old behavior during the support window.

**Phase 4:** Webhook W subscribes to the new event and tests duplicates, ordering, signatures, and replays. Do not stop emitting old notifications while contracts or key consumers have not migrated.

**Phase 5:** Canary per client, monitor 4xx, parse errors, job completions, and webhook failures. Expand gradually after owner confirmation and with a rollback path.

### 26.4. Comparing old/new responses

With the new API response:

~~~json
{
  "shipmentId": "shp-501",
  "status": "RETURNING",
  "eta": null,
  "deliveryWindow": null
}
~~~

Test:

- How mobile handles `RETURNING` and `eta=null`.
- Whether strict SDKs deserialize cleanly.
- Whether ETL records `RETURNING` properly instead of misclassifying as DELIVERED.
- Whether callers authorized only for their tenant's shipments see new fields or unintended extra data.

### 26.5. Do not use compatibility to hide authorization bugs

If a new field `returnReasonInternal` contains sensitive notes, do not add it to public responses simply because "old SDKs ignore unknown fields". **Data minimization and field-level authorization are mandatory**, alongside compatibility.

### 26.6. Readiness criteria per consumer

| Consumer | Acceptance evidence |
| --- | --- |
| M | Tested app 3.x/4.x; UI displays unknown and returning statuses properly |
| J | Tested SDK 2.x/3.x with new field/enum fixtures |
| D | Ran simulated month-end batch; reconciled counts and statuses |
| W | Tested new event, retries, signatures, duplicates, ordering, and DLQ |

Do not mark the entire partner as "migrated" if only one of the four usage paths has upgraded.

## 27. Communicating and governing lifecycle changes

An API change should carry clear enough details for consumer owners to decide.

### 27.1. Suggested change record

~~~yaml
changeId: CHANGE-2026-124
api: Shipments API
operation: GET /v1/shipments/{shipmentId}
proposedChange: Add RETURNING status value
riskCategory: response-enum-expansion
affectedConsumers:
  - mobile-3.x
  - warehouse-java-sdk-2.x
  - monthly-etl
status: impact-assessment
migration:
  - addUnknownStateFallback
  - regenerateAndTestSdk
  - updateDataWarehouseMapping
rollout:
  - optInPartners
  - canary
  - gradualEnablement
rollback:
  - disableNewStatusEmissionWhereBusinessSafe
validation:
  - consumerContractTests
  - parserTests
  - endToEndBusinessChecks
~~~

This is an **illustrative internal governance template**, not a standard OpenAPI schema. In practice, add owners, criticality, schedules, and test evidence.

### 27.2. Questions accountable owners must answer

1. Which consumers are still supported?
2. Are there clients whose versions cannot be controlled?
3. Does the change have data, security, legal, or financial impact?
4. Can rollout use opt-in or parallel execution?
5. Is migration needed for historical data/ETL?
6. Are sandbox/mocks, SDKs, and test fixtures ready before rollout?
7. Can we roll back without corrupting newly committed state?
8. Who monitors dashboards/alerts?
9. When can old behavior be retired?
10. How will migration success be proven beyond "deployment finished"?

### 27.3. Rollback must also be assessed for compatibility

If the provider starts producing `RETURNING` and then stops emitting it, **resources already in `RETURNING` still exist**. Code rollback does not automatically revert data to old statuses. Plan for **data already written under new schemas/semantics** so rollback does not leave the system unable to read its own data.

### 27.4. Historical data outlives clients

An old webhook may sit in a DLQ awaiting manual replay, an old report may contain two-year-old enums, and records in a data lake may use retired fields. Contract evolution must account for **data history and readability**, not only live traffic.

## 28. Misconceptions to avoid

| Misconception | More accurate view |
| --- | --- |
| "Adding a JSON field is always backward compatible." | Strict parsers, ETL schemas, nullability, and performance can be affected |
| "Optional means it can return null." | Optional and nullable are two distinct properties |
| "A new enum is just adding a value." | Closed enums/switches can crash or misbehave |
| "TypeScript unions filter invalid JSON at runtime." | Type systems do not validate network data at runtime |
| "Unchanged API path means non-breaking." | Semantics, statuses, auth, timeouts, and pagination can change |
| "Green OpenAPI diff means clients are safe." | Tools do not know all runtime/operational contracts |
| "New SDK tests passing means all clients pass." | Old binaries/SDKs still exist |
| "Web apps always deploy alongside providers." | Stale tabs/caches/offline and other environments persist |
| "Mobile users update immediately." | Old versions linger for long periods |
| "Partner A is a single consumer." | One partner may run multiple apps, batches, and receivers |
| "No traffic for a week means unused." | Monthly/quarterly jobs may not have run yet |
| "Same JSON shape preserves behavior." | Status meanings, units, defaults, and ordering can still change |
| "Only success responses matter." | Error codes, Retry-After, and timeouts govern recovery |
| "Clients should treat unknown enums as success." | Sensitive states must fail safe |
| "Changing 201 to 202 breaks nothing." | Clients must track operations rather than assuming completion |
| "New webhooks do not affect REST consumers." | Consumers may rely on both REST and webhooks |
| "Lowering rate limits is unrelated to compatibility." | Batches and retries can stall |
| "Version v2 solves everything." | V2 still needs schemas, semantics, migration, and testing |
| "Deprecated means the endpoint is shut off." | Deprecation is a warning/transition notice, not removal |
| "A Sunset header suffices to inform partners." | Multi-channel notices and confirmations are required |
| "Compatibility requires keeping security holes." | Security fixes may be mandatory; support legitimate migration |
| "Code rollback reverts new data." | Committed data may need migration or backward readers |
| "HTTP 200 means batches lost no data." | Records can be dropped or duplicated without HTTP errors |

## 29. Self-check questions

**Question 1.** An API adds optional `deliveryWindow` to the response. Can we conclude it is compatible yet?

**Answer:** No. Must check strict parsers, ETL schemas, nullability, response sizes, and the actual consumers reading the response.

**Question 2.** Why can adding enum value `RETURNING` be riskier than adding a new string field?

**Answer:** Clients may use closed enums or exhaustive switches with no unknown branch, causing crashes or wrong workflow decisions.

**Question 3.** Provider adds required request field `salesChannel`. What happens to old clients?

**Answer:** Clients omitting that field receive validation errors. Safe optional/default handling, migration, or a new version is needed before making it required.

**Question 4.** Why can changing POST from 201 to 202 be breaking even with the same URL?

**Answer:** 201 usually denotes the resource was created successfully, whereas 202 only accepts a job; clients must understand operation IDs and track the final result.

**Question 5.** A batch runs only at month-end. One week of telemetry shows zero requests. Can the endpoint be retired?

**Answer:** Insufficient evidence. Must check business cycles, owners, contracts, job schedules, and historical data.

**Question 6.** Do consumer-driven contract tests completely replace E2E tests?

**Answer:** No. They verify documented expectations; you still need to test behavior, performance, authorization, retries, real data, and end-to-end outcomes.

**Question 7.** A typed SDK parser rejects unknown JSON properties, while web JS ignores them. Is the API compatible?

**Answer:** It can only be called compatible with **web JS in the tested scenario**; it is not compatible with the strict SDK.

**Question 8.** How can changing a collection's default sort break a batch job?

**Answer:** Combined with pagination and changing data, it can cause the batch to skip or double-read records; stable sorting, cursor/snapshot contracts, and tests are needed.

**Question 9.** Why is changing an auth scope a contract change even if request/response JSON is unchanged?

**Answer:** Previously valid tokens may receive 403; owners must provision new scopes and update flows.

**Question 10.** Should cross-tenant data leakage be kept to avoid breaking old clients?

**Answer:** No. Fix permissions and security; help consumers migrate to legitimate access instead of preserving vulnerabilities.

**Question 11.** The provider rolled out a new status and wants to roll back. What is the risk?

**Answer:** Data already storing the new status may be unreadable by old code. Rollback must account for both data and readers.

**Question 12.** Why is treating an unknown status as `PAID` in a client dangerous?

**Answer:** It can trigger incorrect shipping, reconciliation, or payment collection. Unknown states must be handled safely, never equated with success states.

## 30. Checklist for evaluating changes by consumer type

- [ ] Listed actual **consumer IDs, owners, versions, operations, and frequencies**.
- [ ] Accounted for offline clients, old mobile apps, monthly/quarterly batches, and webhook receivers.
- [ ] Classified changes across **request/response/error/auth/pagination/webhook/operational semantics**.
- [ ] Evaluated **new provider with old client** and **new client with old server** during mixed-version rollouts.
- [ ] Did not assume "additive response field" is guaranteed compatible.
- [ ] Checked strict parsers, unknown fields, generated SDKs, and nullability.
- [ ] Distinguished **absent, null, empty, default** in schema and business logic.
- [ ] Tested new enums against old clients with unknown/fail-safe policies.
- [ ] Checked type/precision, currency units, timestamps, timezones, and large IDs.
- [ ] Verified HTTP statuses, error codes, Content-Type, Retry-After, and retry semantics remain appropriate.
- [ ] Switched 201 → 202 only when clients understand operation statuses and async outcomes.
- [ ] Evaluated OAuth scopes, audience, tenant, and field-level authorization.
- [ ] Tested pagination, sort/filter, totalCount, cursor TTL, and consistency.
- [ ] Reviewed URIs, methods, headers, caching, ETag/If-Match, and content negotiation.
- [ ] Prepared migration plans for webhook schemas, event types, signatures, ordering, retries, and replays.
- [ ] Verified latency, payload size, rate limits, quotas, concurrency, and retention do not disrupt consumers.
- [ ] Built a **consumer impact matrix** with evidence and owners, not just a breaking label.
- [ ] Ran static OpenAPI diffs **and** contract/integration/e2e tests with in-use SDKs.
- [ ] Covered rare scenarios, errors, concurrency, timeouts, and boundary data.
- [ ] Planned canary/opt-in by **consumer type**, not just overall traffic percentage.
- [ ] Set up metrics for HTTP statuses, parse errors, business outcomes, webhook failures, and missing records.
- [ ] Used **expand–migrate–contract**, versioning, or feature negotiation when migration is needed.
- [ ] Planned Deprecation/Sunset schedules, guides, multi-channel notices, and owner support.
- [ ] Refused to retain insecure behavior solely for compatibility.
- [ ] Accounted for **data written under new schemas/semantics** in the rollback plan.
- [ ] Confirmed readiness for each client/SDK/job/receiver, not just one partner overall.
- [ ] Defined a plan for consumers who fail to upgrade on time or cannot be reached.
- [ ] Recorded final decisions as traceable **contracts and test evidence**.

## 31. Conclusion and references

**API compatibility is a relationship between a provider's change and each specific consumer's behavior**, not an absolute property established by a schema diff alone. A new JSON field may be safe for a flexible frontend yet break a strict SDK parser. A new enum may cause an old mobile app to misinterpret state. A non-JSON change such as lowering rate limits, altering HTTP statuses, permissions, or webhook retention can also break integrations.

When evaluating changes, **inventory consumers**, analyze request/response directions, capture expectations via contract tests, test real versions, build an **impact matrix**, roll out incrementally, and monitor business outcomes. When old behavior cannot be preserved, establish clear **opt-in, new versions, migrations, and deprecation/sunset** plans with explicit milestones and ownership.

Most importantly, ask **"How will this consumer interpret and act on the new data/outcome?"** That allows API contracts to evolve responsibly while preserving reliability, security, and integrability across dependent systems.

**Guiding references:** OpenAPI Specification 3.1; JSON Schema 2020-12; RFC 9110 (*HTTP Semantics*); RFC 9111 (*HTTP Caching*); RFC 9457 (*Problem Details for HTTP APIs*); RFC 8594 (*The Sunset HTTP Header Field*); RFC 9745 (*The Deprecation HTTP Response Header Field*); RFC 7386 (*JSON Merge Patch*); CloudEvents Specification 1.0 (when using standard event envelopes); consumer-driven contract testing and expand–migrate–contract practices. All URIs, data, SDK versions, upgrade schedules, limits, and policies in this lesson are learning examples and must be verified against real contracts and environments.
