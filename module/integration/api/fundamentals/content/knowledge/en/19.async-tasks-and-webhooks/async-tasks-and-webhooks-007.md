# Notification Structure with Event Identity, Timestamps, and Versioning

An order management system runs an asynchronous report export task. When the report finishes, the service sends a webhook to a partner application. Flaky networks cause the same notification to be delivered twice. Meanwhile, a newer `order.updated` event might arrive before an older one because a broker redelivered out of order. If the consumer only sees `"Order has changed"` without knowing **which event**, **when it occurred**, **which version**, and **which object**, it cannot distinguish duplicates from new events and may update data incorrectly.

A structured **event notification** carries more than business data; it needs an **envelope** describing the event's identity, context, and contract. This lesson focuses on three particularly critical groups of information:

1. **Event identity:** identifies *one specific occurrence*, staying stable across all replays and redeliveries.
2. **Timestamps:** express *when the business fact happened*, separate from when the notification was recorded, sent, or received.
3. **Versions:** distinguish *schema version* from *resource state version / change sequence*; never substitute timestamps for versions.

This lesson belongs to the chapter **Long-Running Tasks, Asynchronous Processing, and Webhooks** of module `INTEGRATION_API_FUNDAMENTALS`, where APIs are treated as **communication contracts between systems**. Envelope design must combine HTTP request–response, data schemas, producer/consumer compatibility, webhook security, idempotency, reliability, performance, and observability.

The `example.test` domains, event types, headers, and illustrative schemas below are **conventions of a hypothetical API**. When referencing CloudEvents, this lesson clearly specifies which members belong to the CloudEvents specification; custom-designed extensions must never be mistaken for standard attributes.

## 1. Distinguishing Task, Event, Notification, and Delivery Attempt

Four related yet distinct concepts:

| Concept | Meaning | Example |
|---|---|---|
| **Job / task** | Resource representing work with its own lifecycle | `job_72` exporting order reports |
| **Domain event** | A business fact that has happened | Report `job_72` completed |
| **Event notification** | Event representation sent via broker/webhook | JSON containing `eventId`, `type`, `occurredAt`, and `data` |
| **Delivery attempt** | One try transmitting the notification to a consumer | Webhook sent at 10:02, retried at 10:03 |

A job can emit multiple events: `job.queued`, `job.started`, `job.completed`. **Different events must have different event identities.** Conversely, the same `job.completed` event may be delivered three times via webhook; **all three deliveries must reference the same event ID** when they are redeliveries of the same event.

```mermaid
flowchart TD
    J["Job job_72"] --> E1["Event evt_001: job.queued"]
    J --> E2["Event evt_002: job.started"]
    J --> E3["Event evt_003: job.completed"]
    E3 --> D1["Delivery attempt 1: timeout"]
    E3 --> D2["Delivery attempt 2: HTTP 503"]
    E3 --> D3["Delivery attempt 3: HTTP 204"]
```

A key property is that **event ID stays durable across delivery retries**; `jobId` is also durable, but its job is **identifying the job**, not identifying a single state change. Delivery attempts can have their own IDs for operational tracing, yet must never replace the event ID.

## 2. Why Event Name and Payload Alone Are Not Enough

Suppose a webhook contains only:

```json
{
  "event": "order.shipped",
  "orderId": "ord_2048"
}
```

The consumer does not know:

- Is this the first time seeing the event or a webhook retry?
- Which tenant and source does `ord_2048` belong to?
- When was "shipped" recorded? When was the notification emitted?
- Was a newer `order.delivered` event already processed earlier?
- Which schema version does the payload follow?
- Could a data format change cause older consumers to misinterpret it?
- Should current state be fetched from the API rather than trusting a late event?

A **consistent envelope** answers these questions. However, an envelope **does not automatically guarantee safety**: consumers still must verify the webhook, check data permissions, deduplicate, and handle out-of-order arrivals per contract.

## 3. Recommended Envelope: Separating Metadata From Data

Example event when an order transitions to shipped:

```json
{
  "eventId": "evt_8f76a6d2",
  "source": "order-service",
  "type": "order.shipped",
  "subject": "orders/ord_2048",
  "occurredAt": "2026-11-27T08:10:04.125Z",
  "publishedAt": "2026-11-27T08:10:04.310Z",
  "schemaVersion": "1.0",
  "resourceVersion": 18,
  "correlationId": "corr_checkout_2048",
  "tenantId": "tenant_A",
  "data": {
    "orderId": "ord_2048",
    "status": "shipped",
    "shipmentId": "shp_501",
    "carrierCode": "carrier_example"
  }
}
```

This is a **custom application schema**, not a mandatory JSON standard. Field names like `eventId`, `publishedAt`, `resourceVersion`, and `tenantId` must be explicitly documented.

### Field Groups and Functions

| Field | Example | Used For |
|---|---|---|
| `eventId` | `evt_8f76a6d2` | Uniquely identify the event within scope; prevent reprocessing |
| `source` | `order-service` | Emitter / identity namespace |
| `type` | `order.shipped` | Business meaning of the event |
| `subject` | `orders/ord_2048` | Target object the event concerns |
| `occurredAt` | RFC 3339 timestamp | Time the business event was recorded |
| `publishedAt` | RFC 3339 timestamp | Time producer/relay emitted the message per policy |
| `schemaVersion` | `1.0` | Version of **message structure** |
| `resourceVersion` | `18` | State version / change sequence of the resource |
| `correlationId` | `corr_checkout_2048` | Links event to broader business flow |
| `tenantId` | `tenant_A` | Data-partitioning context; does not grant permissions |
| `data` | Event object | Business payload for that event type |

If a consumer only handles `order.shipped` to show a "Track shipment" button, it needs `type` and `data`. If it maintains an order status projection, it also needs **ID, version, and ordering rules**. If it receives the same webhook again, it needs **event ID to deduplicate**.

**Never fold delivery status (`deliveryAttempt`, `deliveredAt`) into the logical identity of the event** in a way that turns each retry into a "new event." Put those fields in a separate transport envelope, headers, or delivery logs while keeping the original event immutable.

## 4. Event Identity: `eventId`, `source`, and Uniqueness

An `eventId` must identify **one specific occurrence**. No single ID format is mandatory: producers can use random UUIDs, ULIDs, or event-store IDs as long as they satisfy the contract and uniqueness.

### Uniqueness Scope

Two common design options:

1. **Global event ID:** every event across a platform has a globally unique ID.
2. **Unique per source:** the pair **`(source, eventId)`** is unique.

Both work if producer and consumer agree. In CloudEvents, identity requires **`source + id`** uniquely identifying an event within the source's scope. With custom envelopes, never assume all partner systems use the same scope.

### Three Cases to Distinguish

| Scenario | `eventId` | `subject` | Interpretation |
|---|---|---|---|
| Webhook retry of same `order.shipped` | **Same** | `orders/ord_2048` | Redelivery of the same event |
| `order.shipped` then `order.delivered` | **Different** | May be **the same** | Two distinct business events |
| Two separate orders marked shipped | **Different** | **Different** | Two objects and two events |

**Never use `orderId` as `eventId`.** One order undergoes multiple changes; deduplicating by order ID causes consumers to drop valid subsequent events.

### Can a Payload Hash Serve as `eventId`?

Not by default. Two distinct events may have identical payloads (e.g., two identical alerts); the same event could serialize with different whitespace or JSON formatting. Using content-based IDs requires **explicit semantics and canonicalization**. A producer-issued, stable event ID is usually clearer.

## 5. Event ID Differs From Request ID, Delivery ID, and Business Operation ID

Example of an ordering action:

```text
HTTP request ID:       req_71
Business operation ID: checkout_2048
Resource ID:           ord_2048
Event ID:              evt_8f76a6d2
Webhook delivery ID:   del_991
Trace ID:              73b2c5... (per tracing system)
```

Each ID answers a different question:

- **Request ID:** which HTTP call is being logged?
- **Business operation ID:** which business intent needs idempotency across requests?
- **Resource ID:** which resource was created or modified?
- **Event ID:** which event occurred?
- **Delivery ID:** which notification send attempt is this?
- **Trace ID:** which technical spans belong to the same execution chain?

One request can emit **multiple events**. One event can be sent via **multiple deliveries** to **multiple subscribers**. **Never use request ID to deduplicate events**: one request can produce several changes, and an event can be replayed long after the original request ended.

## 6. Type and Subject: "What Happened" and "To Whom"

`type` should express a **past-tense event that already happened**, for example:

```text
order.created
order.shipped
order.cancelled
payment.capture.succeeded
report.export.completed
report.export.failed
```

Type names need clear semantics: `order.shipped` should reflect a domain-confirmed status, not merely "sent command to carrier." If an event only expresses an intent or command, name and contract it accordingly, e.g., `shipping.requested`.

### Do Not Reuse One Event Type for Everything

**Poor:** using only `order.changed` and forcing consumers to guess from arbitrary fields.

**Reasonable when appropriate:** using explicit types for key business events, or an `order.updated` event carrying a standardized **change-set/version**. The crux is that consumers know **whether this is a fact or command**, what state to infer, and how to update.

### Subject Is Not Access Permission

`subject: "orders/ord_2048"` identifies the target object, yet **does not prove the subscriber is allowed to view that order**. Producers must restrict subscriptions by tenant, event type, and fields; receivers must authenticate the source and handle data within granted scope.

## 7. Timestamps: `occurredAt`, `recordedAt`, `publishedAt`, `receivedAt`

An event passes through multiple timestamps:

```mermaid
flowchart LR
  A["Business event occurred<br/>occurredAt"] --> B["Event/outbox written<br/>recordedAt"]
  B --> C["Relay emits message<br/>publishedAt"]
  C --> D["Consumer receives<br/>receivedAt"]
  D --> E["Consumer finishes processing<br/>processedAt"]
```

Not every API must expose all timestamps. Still, avoid collapsing them into one ambiguous `timestamp` field when consumers need to distinguish them.

| Milestone | Set By | Meaning | Include in Event Body? |
|---|---|---|---|
| `occurredAt` | Domain/producer | When the business event was recorded | Usually helpful |
| `recordedAt` | Event store/DB | When the event was durably persisted | Architecture-dependent |
| `publishedAt` | Producer/relay | When emission was recorded | Contract-dependent; if per-delivery, keep in delivery metadata |
| `deliveredAt` | Delivery infrastructure | When an attempt was sent to subscriber | Usually in delivery logs/metadata |
| `receivedAt` | Consumer | When receiver received the event | Recorded by consumer, never trusted from producer |
| `processedAt` | Consumer | When event was durably processed | Recorded by consumer |

**Important:** if `publishedAt` changes on every retry, placing it inside an **immutable event body** breaks payload immutability. Either define `publishedAt` as "first publish of the event" and keep it fixed, or move per-attempt timestamps to separate **delivery metadata**.

### Delivery Latency

Suppose:

```text
occurredAt:  2026-11-27T08:10:04.125Z
recordedAt:  2026-11-27T08:10:04.180Z
publishedAt: 2026-11-27T08:10:04.310Z
receivedAt:  2026-11-27T08:10:06.140Z
processedAt: 2026-11-27T08:10:06.300Z
```

From this you can compute emission and processing latency for monitoring. However, subtracting timestamps from **two different machines** can be wrong if clocks drift; measure with reliable clocks, account for skew, and never treat a negative difference as "the event went backward in time."

## 8. Timestamp Formats: ISO 8601 / RFC 3339 and Timezones

For APIs exchanging absolute instants, use **RFC 3339 date-time** format with an explicit offset, typically normalized to UTC:

```text
2026-11-27T08:10:04Z
2026-11-27T08:10:04.125Z
2026-11-27T15:10:04+07:00
```

These three example strings represent the exact same instant when converted properly. Avoid timezone-less strings:

```text
2026-11-27 08:10:04
27/11/2026 08:10
```

Such strings depend on regional interpretation and cause bugs for international consumers.

### Contract Rules to Specify

1. **Timezone:** UTC with `Z` suffix or explicit offset.
2. **Precision:** seconds, milliseconds, or microseconds; never assume `.123` is always present.
3. **Time semantics:** occurred, recorded, or sent?
4. **Acceptance bounds:** are future or very old timestamps valid for this event type?
5. **Parsing:** use standard libraries; never do naive string comparisons across differing formats/offsets.
6. **Display:** consumers may convert to user local timezones without discarding the machine value.

**Timestamps do not guarantee causal ordering.** Two services may have skewed clocks; two events can share the same timestamp; and relays can emit a later event before an earlier one.

## 9. Three Distinct Kinds of "Version" to Separate

An undefined `version` field is a frequent source of bugs. There are at least three layers:

| Version Kind | Example | Answers the Question | Managed By |
|---|---|---|---|
| **Schema version** | `schemaVersion: "1.0"` | Which structure should parse this envelope/payload? | Producer + schema contract |
| **Resource / aggregate version** | `resourceVersion: 18` | Which revision of this order is this under the versioning model? | Domain/state store |
| **Protocol/specification version** | CloudEvents `specversion: "1.0"` | Which **envelope standard** version does this message follow? | Protocol specification |

There are also `apiVersion` (public REST API version), `businessRuleVersion` (if domain rules truly need it), and `trace/span version`. **They are not interchangeable.**

### `schemaVersion` Does Not Determine Order

Two events:

```json
{"eventId":"evt_101","subject":"orders/ord_2048","schemaVersion":"2.0","resourceVersion":17}
```

```json
{"eventId":"evt_102","subject":"orders/ord_2048","schemaVersion":"1.0","resourceVersion":18}
```

A producer might emit schema 1.0 to an older subscriber for a newer change; **`resourceVersion` 18 is newer than 17**, even though `schemaVersion` is smaller. Consumers must never compare `schemaVersion` to decide which order state is newer.

### `resourceVersion` Does Not Replace `eventId`

Two events of different types may reference the same resource version if the producer emits multiple facts from one transaction. If a system needs a **per-event** order on an aggregate, define a dedicated `aggregateSequence` and monotonic assignment rules. Never assume every event increments `resourceVersion` by exactly one unless promised by the contract.

## 10. Sequence / `resourceVersion` and Out-of-Order Notifications

Suppose order state updates:

```text
Resource ord_2048
version 17: confirmed
version 18: shipped
version 19: delivered
```

Producer emits:

```json
{
  "eventId":"evt_ship_18",
  "type":"order.shipped",
  "subject":"orders/ord_2048",
  "resourceVersion":18,
  "data":{"status":"shipped"}
}
```

```json
{
  "eventId":"evt_deliver_19",
  "type":"order.delivered",
  "subject":"orders/ord_2048",
  "resourceVersion":19,
  "data":{"status":"delivered"}
}
```

The broker might deliver version 19 **before** version 18. If a consumer overwrites its projection on every received event without checking versions, state **regresses from delivered back to shipped**.

### Snapshot Events vs. Delta Events Require Different Handling

- **Snapshot / state-after events:** if an event carries **sufficient full state** at `resourceVersion`, consumers can apply newer versions and discard older ones, per contract.
- **Delta events:** events like "decrement stock by 3" or "transfer +1 usage credit." If version 18 is missing when version 19 arrives, the consumer **cannot safely skip delta 18**; it must buffer, replay/rebuild, or query authoritative state.

Merely doing:

```typescript
if (incoming.resourceVersion > stored.resourceVersion) {
  stored.status = incoming.data.status;
}
```

works for **some state-after projections**, yet is **invalid by default for delta events**.

### When Gap Detection Is Needed

If the producer promises a contiguous sequence per aggregate, the consumer can check:

```text
expected = lastAppliedSequence + 1

incoming == expected  -> apply event
incoming <= last       -> stale duplicate/out-of-order; check event ID
incoming > expected    -> gap present, must buffer/replay/resync
```

If the system does not guarantee an event per increment or filters events per subscription, **gaps can be normal**. Document the sequence and projection model before enabling gap detection.

## 11. Timestamps Are Not Reliable Ordering Keys

A common bug:

```typescript
if (event.occurredAt > current.lastEventTime) {
  apply(event);
}
```

This fails when:

- Two events share the same timestamp due to coarse precision.
- Two producers have skewed clocks.
- An event is recorded later while `occurredAt` refers to an earlier business time.
- A relay publishes late or retries.
- A step in a saga creates events with timestamps differing from commit order.
- The consumer receives a fresh snapshot from another source.

**When order affects correctness**, use a sequence/version **issued by a single authority responsible for that ordering scope**—such as an aggregate transaction, a partition-scoped log offset as published, or an appropriate multi-leader version. Timestamps provide **time semantics and observability**, not guaranteed causal order.

Never use a **single Kafka partition offset** to infer system-wide order across multiple partitions. For per-order ordering, configure partitioning/keys or versioning properly and still expect redeliveries.

## 12. Separating Event Schema From Delivery Structure

A webhook JSON delivery can be divided into:

```mermaid
flowchart TB
  A["HTTP delivery envelope"] --> H["Method POST, URL, headers, signature, attempt"]
  A --> B["Event envelope (stable)"]
  B --> C["eventId, source, type, subject"]
  B --> D["occurredAt, schemaVersion, resourceVersion"]
  B --> E["data: business payload"]
```

- **HTTP delivery metadata:** request URL, signature, signing timestamp, delivery attempt, retry schedule, HTTP status.
- **Event envelope:** event identity and context; kept immutable across retries.
- **Event payload (`data`):** details specific to the event type.

Separating these three layers lets consumers **deduplicate by event ID**, verify signatures by **delivery request**, and select schema parsers by **event type + schema version**, without mixing transport details into domain models.

## 13. CloudEvents: A Popular Envelope Standard

**CloudEvents 1.0** is a specification for consistent event metadata exchange. **Required** context attributes in CloudEvents are:

| Attribute | Role |
|---|---|
| `specversion` | CloudEvents version, e.g., `"1.0"` |
| `id` | Unique event ID within the scope of `source` |
| `source` | URI-reference identifying the event's source |
| `type` | Event type |

**Optional** attributes include `subject`, `time`, `datacontenttype`, and `dataschema`. `data` holds the event payload if present. CloudEvents does not require every event to carry a payload.

### Structured JSON Mode

```http
POST /webhooks/events HTTP/1.1
Content-Type: application/cloudevents+json
X-Webhook-Timestamp: 1795767004
X-Webhook-Signature: <signature-value>

{
  "specversion": "1.0",
  "id": "evt_8f76a6d2",
  "source": "/services/order",
  "type": "com.example.order.shipped",
  "subject": "orders/ord_2048",
  "time": "2026-11-27T08:10:04.125Z",
  "datacontenttype": "application/json",
  "dataschema": "https://api.example.test/event-schemas/order-shipped/1-0.json",
  "data": {
    "orderId": "ord_2048",
    "status": "shipped",
    "resourceVersion": 18
  }
}
```

This example uses **CloudEvents structured mode** with media type `application/cloudevents+json`; the `X-Webhook-*` headers are **signature conventions of the example system**, not required CloudEvents fields.

**Important note:** `specversion: "1.0"` is the **CloudEvents specification version**, not the `order.shipped` event schema version. `dataschema` can point to a separate schema document; `resourceVersion` here is a **business field inside `data`**. If the system needs a dedicated `schemaVersion`, define it cleanly in the contract without calling it a required CloudEvents attribute.

### Binary Mode (Metadata in Headers)

CloudEvents offers another HTTP binding: placing metadata in `ce-*` headers while the body holds the event data:

```http
POST /webhooks/events HTTP/1.1
Content-Type: application/json
ce-specversion: 1.0
ce-id: evt_8f76a6d2
ce-source: /services/order
ce-type: com.example.order.shipped
ce-subject: orders/ord_2048
ce-time: 2026-11-27T08:10:04.125Z

{"orderId":"ord_2048","status":"shipped","resourceVersion":18}
```

In binary mode, `Content-Type` describes **the data body**, while CloudEvents metadata sits in headers. When receiving webhooks, consumers must know **which binding/mode is supported**; never run a structured-JSON parser on a binary-mode body or vice versa.

**Using CloudEvents is not mandatory** for every API; a custom envelope is equally valid when clearly contracted. If choosing CloudEvents, obey the semantics of its standard attributes instead of redefining `id`, `source`, or `time`.

## 14. Choosing Between a Custom Envelope and CloudEvents

| Criterion | Custom Envelope | CloudEvents |
|---|---|---|
| Field names | Choose your own (`eventId`, `occurredAt`, ...) | Standard (`id`, `source`, `type`, `specversion`, ...) |
| Shared tooling support | Depends on integration ecosystem | Existing tooling and protocol bindings |
| Domain rule control | Flexible | Domain extensions/payloads still producer-defined |
| Schema responsibility | Must publish and test yourself | **Still** must publish `data` schema and evolution |
| Risks | Inconsistent conventions across services | Misusing the spec or assuming the standard solves business logic |
| Implementation effort | Can be low for small systems | Helpful across polyglot ecosystems |

**More important than format is a complete contract**: stable ID, source, event type, meaningful timestamps, schema, version/order if needed, plus retry/idempotency/security policies.

Avoid **half-CloudEvents, half-custom** mixtures without clear rules: e.g., declaring `specversion: "1.0"` while using `id` as a job ID and regenerating it on every webhook retry violates CloudEvents event identity semantics.

## 15. Schema Version: Consumers Must Interpret Payloads Correctly

An `order.shipped` event starts with:

```json
{
  "schemaVersion": "1.0",
  "data": {
    "orderId": "ord_2048",
    "status": "shipped"
  }
}
```

Later the producer wants to add `shipmentId` and `carrierCode`:

```json
{
  "schemaVersion": "1.1",
  "data": {
    "orderId": "ord_2048",
    "status": "shipped",
    "shipmentId": "shp_501",
    "carrierCode": "carrier_example"
  }
}
```

This **can** be an additive compatible change, depending on the consumer:

- If consumers tolerate unknown fields, new fields usually do not break them.
- If consumers enforce `additionalProperties: false` or strict decoders, new fields can **break**.
- If the producer alters the meaning of `status` while keeping the field name, that is a **semantic** change, not merely syntactic.
- If consumers implicitly assume an enum has two values, adding a third value can break logic too.

### Compatibility Rules to Agree Upon

| Change | Risk | Guidance |
|---|---|---|
| Add optional field | Usually low, not guaranteed | Consumers tolerate unknown fields |
| Add required field in producer payload | Old/new consumers may diverge | Evaluate required/default rules and rollout order |
| Rename field | High | Dual-support transition or new version/type |
| Change `amount` from integer to string | High | Avoid silent changes; use a compatible version |
| Change `amount` unit from dollars to cents | Very high | Create new contract, include unit metadata |
| Add new event type | Old consumers may not recognize it | Safe default ignore/dead-letter policy |
| Remove a field still in use | High | Deprecation + migration |
| Change `eventId` across retries | Breaks idempotency | Never treat as routine schema migration |
| Change `resourceVersion` rules | Can break ordering | Explicit versioning / consumer strategy change |
| Change `occurredAt` meaning to `sentAt` | Breaks time semantics | Separate fields, announce change |

**There is no automatic rule that "bumping minor is always compatible"** unless producer and consumer agree on parsing and semantics. Formats like `1.0`, `1.1`, or schema URIs identify contracts; they do not replace compatibility testing.

## 16. JSON Schema for an Event Envelope

An illustrative JSON Schema (JSON Schema Draft 2020-12) for a custom envelope:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://api.example.test/event-schemas/order-shipped/1-0.json",
  "title": "OrderShippedEventV1",
  "type": "object",
  "required": [
    "eventId",
    "source",
    "type",
    "subject",
    "occurredAt",
    "schemaVersion",
    "resourceVersion",
    "data"
  ],
  "properties": {
    "eventId": {"type": "string", "minLength": 1, "maxLength": 128},
    "source": {"type": "string", "minLength": 1},
    "type": {"const": "order.shipped"},
    "subject": {"type": "string", "minLength": 1},
    "occurredAt": {"type": "string", "format": "date-time"},
    "publishedAt": {"type": "string", "format": "date-time"},
    "schemaVersion": {"const": "1.0"},
    "resourceVersion": {"type": "integer", "minimum": 1},
    "correlationId": {"type": "string"},
    "tenantId": {"type": "string"},
    "data": {
      "type": "object",
      "required": ["orderId", "status", "shipmentId"],
      "properties": {
        "orderId": {"type": "string"},
        "status": {"const": "shipped"},
        "shipmentId": {"type": "string"},
        "carrierCode": {"type": "string"}
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": true
}
```

Key things to understand:

- `required` expresses fields the producer commits to supplying; optional fields are omitted per policy.
- `format: "date-time"` specifies intended format, yet **whether validators actually enforce `format`** depends on validator config/library; never rely solely on annotations.
- `additionalProperties: true` supports **forward compatibility**. It does not authorize consumers to rely on arbitrary uncontracted fields for business decisions.
- To cap overly large messages, enforce **HTTP body size caps**, JSON depth/array limits, and active validation; JSON Schema does not replace resource protection.
- This schema is **specific to `order.shipped` version 1.0**; it cannot blindly apply to every `type`.
- A schema cannot guarantee globally unique IDs or atomic `resourceVersion` increments: those are **operational/domain invariants**.

### Distributing Schemas

Schemas can be published under immutable versioned URLs or a schema registry. Once `.../1-0.json` is published, **never make breaking edits** under that same URI if consumers cache or verify checksums. For breaking semantics, issue a new version or event type with a migration plan.

## 17. Should Event Payloads Contain Snapshots, Deltas, or References?

Three common notification styles:

| Style | Example | Pros | Trade-Offs |
|---|---|---|---|
| **Snapshot / state-after** | `{"orderId":"...","status":"shipped","version":18}` | Simple projection updates; can discard stale versions | Larger payloads, field-exposure risk |
| **Delta** | `{"field":"status","from":"confirmed","to":"shipped"}` | Compact, expresses exact change | Needs ordering/gap handling and prior state |
| **Notification / reference** | `{"orderId":"...","resourceVersion":18}` | Minimal sensitive data; consumer GETs state | Extra network call; may observe a newer state |

For partner webhooks, **reference-only** is useful when permissions are sensitive or representations change fast; the consumer then GETs the API under its own authorization. Clarify **which point in time the event describes** and that GET may return a **newer `resourceVersion`**.

For example, `order.shipped` happened at v18; by the time the consumer processes the notification, the order is already delivered at v19. GET returning v19 is completely normal. Consumers must not treat v19 from GET as contradicting the v18 event.

### Never Transmit Unnecessary Secrets

Even when webhooks are signed, consumers do not automatically need payment tokens, full street addresses, emails, or personal profiles. Restrict payloads to **subscription purpose, tenant, event type, and field authorization**, rather than serializing raw database entities.

## 18. Webhook HTTP: A Clear Delivery Contract

A custom webhook request:

```http
POST /webhooks/orders HTTP/1.1
Host: partner.example.test
Content-Type: application/json
User-Agent: Example-Events/1.0
X-Webhook-Event-ID: evt_8f76a6d2
X-Webhook-Delivery-ID: del_991
X-Webhook-Timestamp: 1795767004
X-Webhook-Signature: <signature-value>

{
  "eventId": "evt_8f76a6d2",
  "source": "order-service",
  "type": "order.shipped",
  "subject": "orders/ord_2048",
  "occurredAt": "2026-11-27T08:10:04.125Z",
  "schemaVersion": "1.0",
  "resourceVersion": 18,
  "data": {
    "orderId": "ord_2048",
    "status": "shipped",
    "shipmentId": "shp_501"
  }
}
```

**Note:** `X-Webhook-*` are purely **illustrative custom-contract headers**, not headers mandated by HTTP or CloudEvents.

The receiver replies quickly after processing or **durably persisting** for background work:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
```

This `2xx` response only means **acknowledgment under the delivery contract**. It does not prove downstream work finished or all consumers processed the order. If the system ACKs after placing into volatile memory, a crash can lose the notification while the producer stops retrying.

### Retrying the Webhook

If delivery attempt `del_991` times out, the producer may retry:

```http
POST /webhooks/orders HTTP/1.1
X-Webhook-Event-ID: evt_8f76a6d2
X-Webhook-Delivery-ID: del_992
X-Webhook-Timestamp: <new-delivery-timestamp>
X-Webhook-Signature: <new-signature>

{...same-logical-event...}
```

- `eventId` **stays unchanged**.
- `deliveryId` may change per attempt.
- Delivery timestamp and signature may be regenerated, because signatures protect against replay and bind to the specific request.
- Event body should keep **immutable semantics and identity**; HTTP transport metadata bytes need not match across attempts.
- Producer and consumer must agree on retry schedules, timeouts, retention, and expiration handling.

**There is no universal HTTP rule dictating which 4xx/5xx codes are retried on webhooks**: each webhook provider must state its policy explicitly. Typically `2xx` counts as ACK; many providers retry on timeouts/5xx, while 4xx and 429 are handled differently.

## 19. Webhook Security: Signatures and Raw Bytes

Webhooks arriving from the internet need sender authentication and integrity protection. TLS protects the connection; **request signatures** add verification of signed content per contract.

Example custom signature contract:

```text
signedBytes = UTF8(timestamp + ".") || rawHTTPBodyBytes
signature  = HMAC-SHA256(webhookSecret, signedBytes)
header     = X-Webhook-Signature: <hex-HMAC>
```

This concatenation is an **example convention**; receivers must implement **the producer's exact algorithm and canonicalization**. Never copy an HMAC recipe from this API onto Stripe, GitHub, or another provider if they sign differently.

### TypeScript/Node Verification Pseudocode

```typescript
import { createHmac, timingSafeEqual } from "node:crypto";

function verifyWebhook(
  rawBody: Buffer,
  timestampHeader: string,
  signatureHex: string,
  secret: Buffer,
  nowSeconds: number
): boolean {
  if (!/^[0-9]{10,}$/.test(timestampHeader)) return false;
  if (!/^[0-9a-fA-F]{64}$/.test(signatureHex)) return false;

  const timestamp = Number(timestampHeader);
  if (!Number.isSafeInteger(timestamp)) return false;
  if (Math.abs(nowSeconds - timestamp) > 300) return false;

  const signedBytes = Buffer.concat([
    Buffer.from(timestampHeader + ".", "utf8"),
    rawBody
  ]);

  const expected = createHmac("sha256", secret)
    .update(signedBytes)
    .digest();
  const provided = Buffer.from(signatureHex, "hex");

  return provided.length === expected.length &&
    timingSafeEqual(provided, expected);
}
```

This pseudocode illustrates **verification for a hypothetical signature format**. In production:

- Verify **raw body bytes before parsing/transforming JSON**; never re-`JSON.stringify`, as whitespace or key order may differ.
- Load secrets from a secure store, supporting controlled rotation by key ID or active key lists.
- Cap request size before buffering raw bodies in memory.
- Bound timestamp skew for replay protection; define clock-skew policy.
- Use constant-time comparison for equal-length MACs instead of ordinary string equality.
- Never log secrets, raw signatures, or sensitive payloads unprotected.
- When retrying webhooks long afterward, producers should generate a **fresh delivery timestamp/signature** per protocol so receivers can validate the time window.

**A valid signature does not mean the event is being processed for the first time**, nor that the payload is authorized for arbitrary tenants. After verification, still perform deduplication, tenant mapping, schema validation, and business authorization.

## 20. Replay and Duplicate Protection: Two Separate Layers

A receiver can get a validly signed HTTP request that is a replay. Two defenses solve distinct problems:

1. **Timestamp/signature window:** limits an attacker's ability to replay an old captured HTTP request after some time.
2. **Event inbox dedup:** prevents the **same valid event** from causing duplicate business effects, even when the provider retries and re-signs with a fresh timestamp.

### Scenarios

| Scenario | Signature / Timestamp | Inbox `eventId` | Desired Outcome |
|---|---|---|---|
| Valid first delivery | Pass | Absent | Process / persist durably |
| Valid retry, fresh signature | Pass | Already processed | ACK without creating new effects |
| Request with altered body | Fail | Untrusted ID | Reject |
| Very old request replayed verbatim | May fail timestamp | Do not trust ID first | Reject |
| Two different event IDs, same business transaction | Both pass | Both new | Business dedup by transaction ID |
| Swapped `eventId` on forged payload | Fails signature | Untrusted new ID | Reject |

**Never use `X-Webhook-Delivery-ID` as the sole key preventing business effects**, because retries get new delivery IDs. And **never use `occurredAt` as the request-signing timestamp**, because an event may be old even while a legitimate retry occurs right now.

## 21. Inbox: Processing At-Least-Once Without Duplicating Effects

Webhooks and message brokers commonly provide **at-least-once delivery**, so consumers must handle duplicates.

An illustrative inbox table:

```sql
CREATE TABLE event_inbox (
  source TEXT NOT NULL,
  event_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  subject TEXT NOT NULL,
  schema_version TEXT NOT NULL,
  payload_digest TEXT NOT NULL,
  status TEXT NOT NULL,
  received_at TIMESTAMPTZ NOT NULL,
  processed_at TIMESTAMPTZ,
  PRIMARY KEY (source, event_id)
);
```

Once the receiver verifies the signature and validates JSON, it can **atomically claim** `(source, eventId)` via an INSERT with a unique constraint.

### Claim Outcomes

| Case | Meaning | Handling |
|---|---|---|
| New insert succeeds | Event not yet seen in this scope | Persist, process, or enqueue durably |
| Conflict, record `PROCESSED` | Event already finished | ACK, do not duplicate side effects |
| Conflict, record `IN_PROGRESS` | Event currently processing or crashed earlier | Wait, resume recovery, or ACK per durable policy |
| Conflict, **different digest** | Same ID with differing content | Integrity/contract incident; never silently overwrite |
| Unknown event version/type | Cannot safely process immediately | DLQ/quarantine or controlled ignore policy |

**Never** split into `if (!exists) { process(); insert(); }` because two workers can both see absent and execute concurrently. Unique constraints and atomic claims/transactions reliably prevent races.

### Consumer Pseudocode

```typescript
async function receiveWebhook(req: WebhookRequest) {
  const raw = req.rawBody;
  verifySignatureOrReject(raw, req.headers);
  const event = parseAndValidateEvent(raw);

  const subscriber = resolveAuthorizedSubscription(
    event.source, event.tenantId, req.webhookEndpointId
  );

  // Transaction/unique constraint picks a single claimant.
  const claim = await claimInboxAtomically(
    subscriber.id, event.source, event.eventId, hash(raw)
  );

  if (claim.kind === "ALREADY_PROCESSED") {
    return { httpStatus: 204 };
  }
  if (claim.kind === "SAME_ID_DIFFERENT_BODY") {
    throw securityOrContractIncident();
  }

  // Only ACK if enqueued durably with recovery support.
  await persistForDurableProcessing(claim, event);
  return { httpStatus: 204 };
}
```

This is pseudocode, not a copy-paste production handler. **Combine inbox claim and durable work persistence within one appropriate transaction/atomic boundary**; if claiming succeeds yet enqueuing fails and you still return 204, the event can be lost. If processing synchronously, ACK after business commit with matching timeout/retry handling.

## 22. Event Dedup Is Not Enough When Two Event IDs Share One Business Effect

A payment provider may emit:

```json
{
  "eventId": "evt_pay_1",
  "type": "payment.succeeded",
  "data": {"providerTransactionId": "txn_900", "amount": 250000}
}
```

and later:

```json
{
  "eventId": "evt_pay_2",
  "type": "payment.succeeded",
  "data": {"providerTransactionId": "txn_900", "amount": 250000}
}
```

The inbox sees two different IDs, so both events are accepted. Yet the business ledger must guarantee **transaction `txn_900` is recorded only once** per scope:

```sql
CREATE UNIQUE INDEX uq_provider_transaction
ON payment_ledger (provider_id, merchant_id, provider_transaction_id);
```

**Event identity** guards against delivery duplication; **business operation identity** guards business effects. Both layers must work together. In domains permitting multiple partial captures, business keys must distinguish each valid capture operation.

## 23. Producer: Event ID Must Be Created Once at Commit Time

When an order service updates an order and sends a webhook, a flawed design is:

```typescript
// WRONG: each relay retry generates a new event ID.
async function publish(order) {
  await sendWebhook({
    eventId: randomId(),
    type: "order.shipped",
    data: { orderId: order.id }
  });
}
```

After a timeout, the relay generates a new ID, making the receiver treat it as a brand-new event; inbox idempotency breaks down.

### Transactional Outbox

A sounder model:

1. Within the same database transaction, update the order and **insert an outbox event with a fixed `eventId`**.
2. Commit order + outbox atomically.
3. Relay reads the outbox and sends the webhook with the **exact stored event ID and payload**.
4. When delivery fails or times out, relay retries per policy without **regenerating the original event**.
5. Receiver uses inbox and business uniqueness to handle redeliveries.

```mermaid
sequenceDiagram
    participant O as Order service
    participant DB as Database
    participant R as Outbox relay
    participant W as Webhook receiver
    O->>DB: Transaction: update order v18 + insert evt_8f76a6d2
    DB-->>O: Commit
    R->>DB: Read pending outbox event
    DB-->>R: Stable eventId/type/version/body
    R->>W: POST eventId=evt_8f76a6d2 (delivery 1)
    W--xR: Timeout after receiver may have stored event
    R->>W: POST same eventId (delivery 2)
    W->>W: Inbox dedupe
    W-->>R: 204 No Content
```

**Outbox protects the intent to emit an event alongside DB commit**; it does **not** automatically guarantee single delivery or single external side effects. Relays can redeliver after crashes, so inboxes remain necessary.

### When Should `resourceVersion` Be Assigned?

If `resourceVersion` tracks changes, assign it **consistently within the resource-updating transaction**. Never assign the version minutes later when the relay sends the webhook, as the resource may have advanced to a newer version, stamping stale versions onto older events.

## 24. Asynchronous Jobs: Completion Events Differ From the Job Resource

An export job has a lifecycle:

```text
queued -> running -> completed
                  -> failed
                  -> cancelled (per allowed rules)
```

Client creates the job:

```http
POST /v1/order-export-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: export-ord-2026-11-a

{
  "from": "2026-11-01",
  "to": "2026-12-01",
  "format": "csv"
}
```

The API may return `201 Created` when a job resource is created or `202 Accepted` per its acceptance contract. Example creating a job resource:

```http
HTTP/1.1 201 Created
Location: /v1/order-export-jobs/job_72
Content-Type: application/json

{
  "id": "job_72",
  "status": "queued",
  "version": 1,
  "statusUrl": "/v1/order-export-jobs/job_72"
}
```

Upon completion, the service emits an event:

```json
{
  "eventId": "evt_export_72_3",
  "source": "report-service",
  "type": "report.export.completed",
  "subject": "order-export-jobs/job_72",
  "occurredAt": "2026-11-27T08:15:30.000Z",
  "schemaVersion": "1.0",
  "resourceVersion": 3,
  "data": {
    "jobId": "job_72",
    "status": "completed",
    "resultAvailable": true
  }
}
```

- `job_72` remains the **work identifier**, used to GET status or download results.
- `evt_export_72_3` is the **ID of one state transition**; webhook retries preserve this ID.
- `resourceVersion: 3` describes the job's state version in this contract, **not the schema version**.
- `occurredAt` is when job completion was recorded, not necessarily when the subscriber received the webhook.
- `resultAvailable: true` only indicates a result exists per contract; avoid bundling long-lived signed download URLs by default.

### Webhooks Are Signals; the Status API Is the Reconciliation Source

Consumers may receive events late, duplicated, or miss them during an outage. For authoritative status:

```http
GET /v1/order-export-jobs/job_72 HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "job_72",
  "status": "completed",
  "version": 3,
  "completedAt": "2026-11-27T08:15:30Z",
  "result": {
    "available": true,
    "expiresAt": "2026-11-28T08:15:30Z"
  }
}
```

**Webhooks do not completely replace status/polling APIs** when consumers need reconciliation, consistency, or artifact retrieval. Downloading files requires dedicated authentication and authorization; never treat possession of an event ID or job ID as download permission.

## 25. Correlation and Causation: Tracing Chains of Events

Suppose checkout creates an order, the order completes payment, and then packing is triggered:

```text
HTTP request req_71
  -> Event evt_order_1 (order.created)
    -> Event evt_payment_2 (payment.succeeded)
      -> Event evt_shipment_3 (shipment.created)
```

Two fields are often helpful:

- **`correlationId`:** identifies a **larger business chain**, e.g., the checkout transaction.
- **`causationId`:** identifies which operation/event directly triggered the current event.

Example:

```json
{
  "eventId": "evt_shipment_3",
  "type": "shipment.created",
  "correlationId": "checkout_2048",
  "causationId": "evt_payment_2",
  "data": {"shipmentId": "shp_501"}
}
```

**Correlation/causation are not event identities** and must never serve as dedup keys. Multiple events within one checkout share `correlationId`; multiple direct consequences can share one `causationId`. In multi-tenant systems, never infer access permissions from correlation IDs.

Trace contexts like `traceparent` can be propagated and logged for observability, provided trust boundaries and sensitive data are controlled. A multi-hour business workflow may span **multiple tracing spans/traces**; never treat an HTTP trace ID as a permanent business identifier.

## 26. Controlling Ordering and Concurrency on Consumers

A consumer updating an order projection must handle:

1. **Already-processed event:** deduplicate by source + `eventId`.
2. **Late-arriving older event:** do not overwrite newer state.
3. **Newer event arriving early:** check sequence/gaps per contract.
4. **Two workers processing the same resource:** update projections via compare-and-swap or database transactions.
5. **Event with differing schema:** parse using exact type/version rather than assuming identical shape.
6. **Unauthorized / wrong-tenant event:** reject processing or quarantine per policy.

SQL example for **state-after events**:

```sql
UPDATE order_projection
SET status = :new_status,
    resource_version = :incoming_version
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND resource_version < :incoming_version;
```

If 0 rows update, it could be due to a stale/duplicate event, a not-yet-created resource, or missing permissions/data. Re-read or conditionally insert per policy rather than assuming "duplicate" solely from 0 affected rows.

If events are **deltas** that must apply contiguously, guard updates with:

```sql
UPDATE inventory_projection
SET quantity = quantity + :delta,
    aggregate_sequence = :incoming_seq
WHERE tenant_id = :tenant_id
  AND sku_id = :sku_id
  AND aggregate_sequence = :incoming_seq - 1;
```

This is a simple example; when unable to update due to a gap, route to pending/replay or resync rather than silently dropping deltas. Both approaches require transactional protection of inbox + projection so workers never "mark processed and crash before applying state."

## 27. Subscriber Version Support and Rollout Strategies

Producers and consumers deploy independently. When a producer wants to evolve a schema:

1. **Publish** the new event/type/version and which fields changed.
2. **Assess existing consumers**: strict parsers, enum handling, unknown-field tolerance.
3. **Write contract tests** over realistic valid events.
4. **Deploy consumers first** if they need to understand both old and new versions.
5. **Roll out the new producer version** via phased rollout or dual-publish as appropriate.
6. **Monitor decode failures and DLQs**, not just HTTP 2xx webhook delivery rates.
7. **Retire the old version** after migration, retention, and replay windows finish.

### Can Dual-Publishing Create Two Events?

If a producer emits both schema 1.0 and 2.0 for two subscribers, decide:

- **Same logical event** in two representations? Each consumer subscription should receive **one appropriate representation** or deduplicate by logical event ID.
- **Two independent event types**? Do not collapse into one transaction if they represent separate facts.
- If each copy receives a different ID and one subscriber gets both, ID-only inbox dedup will not block **double effects**; require business identity and a clear contract.

**Never generate a new event ID merely because a serializer upgraded versions** if both represent the same occurrence. When mapping across an external system that forces new IDs, propagate `originalEventId`/logical identity and published semantics so subscribers do not double-process.

### Unknown Event Types on Consumers

When receiving an unfamiliar `type`:

- **Never assume business success** or feed the payload into another type's parser.
- Can **ignore and ACK** if the subscription contract agrees unknown types are skipped safely.
- Can **quarantine/DLQ** if unknown types signal contract drift needing investigation.
- Returning 5xx forever on an unprocessable unknown type makes producers retry endlessly; define a clear terminal handling strategy.

## 28. Error Codes, ACKs, and Webhook Retries

A webhook receiver can reply with various HTTP statuses. However, **retry rules are a contract between sender and receiver**, never mechanically guessed from status codes alone.

| Response | Typical HTTP Meaning | Delivery Behavior to Publish |
|---|---|---|
| `200 OK` or `204 No Content` | Receiver accepted request | Sender may treat as ACK; clarify durability level |
| `202 Accepted` | Accepted for later processing | Use only if sender treats 202 as ACK and receiver persists durably |
| `400 Bad Request` | Invalid syntax/payload | Usually cannot self-heal by retrying identical bytes |
| `401/403` | Invalid auth/signature or permission | Fix config/secrets, do not hot-retry |
| `409 Conflict` | Contract conflict | Duplicate/in-progress handling varies |
| `413 Content Too Large` | Payload exceeds limit | Change delivery approach, do not resend identical payload |
| `429 Too Many Requests` | Receiver throttling traffic | Backoff, honor `Retry-After` if supplied and supported |
| `500/502/503` | Server/downstream failure | Bounded retries with jitter |
| Timeout / network reset | Outcome **unknown** | Retry same event ID; receiver deduplicates |

### When to ACK Before Business Processing?

Both designs can be valid:

- **Synchronous processing:** verify → validate → business/inbox transaction → commit → `2xx`.
- **Durable enqueue:** verify → validate → atomically store inbox + job in durable queue → `2xx` → async processing.

**Never** parse and return 204 before safely persisting the event in recoverable storage. If the process crashes right after responding, the sender assumes delivery succeeded while the consumer lost the message.

### When Is a DLQ Needed?

Bad signatures, schema violations, or unsupported types can be **permanent** failures. Rather than retrying forever, route to quarantine/DLQ with reason codes, alerts, and post-fix replay; ACK semantics must align with the sender. Never return 2xx for unpersisted data just to cut retry counts.

## 29. Privacy, Tenant Isolation, and Subscription Permissions

A solid event structure also protects data:

- **Subscription authorization:** tenant A may subscribe only to event types and resources tenant A is authorized for.
- **Field-level minimization:** do not ship full customer profiles if only `orderId` and `status` are needed.
- **Never use `eventId` as a bearer token:** knowing an event ID must not grant access to event/order read endpoints.
- **Trusted tenant metadata:** derive from domain/service context, not solely from client-supplied input.
- **Webhook endpoint ownership:** when subscribers register callback URLs, verify subscription management permissions and secrets.
- **Data retention:** enforce valid TTLs on event logs, inbox/outbox, and sensitive payloads to prevent unbounded retention.
- **Observability:** log IDs/metadata under access control; keep raw emails, order IDs, and event IDs out of high-cardinality metric labels.
- **Schema evolution:** newly added sensitive fields must not automatically leak to every existing subscriber.
- **Response bodies:** webhook errors need not expose stack traces, secrets, or other tenants' details.

### Callback URLs and SSRF

If producers allow customers to register webhook URLs, producers can be abused for **SSRF** targeting internal/cloud-metadata addresses or following redirects into restricted networks. Validate URLs, require HTTPS, block internal/link-local/metadata IPs per policy, check DNS resolution and revalidate at connect time, and restrict redirects, ports, timeouts, response sizes, and retry counts.

This protects **the producer sending webhooks**, separate from the receiver verifying signatures. A user-supplied callback URL is never automatically safe to receive arbitrary sensitive data.

## 30. Observability: Tracking Events, Deliveries, and Business Effects Separately

Delivering an event 5 times does not mean the business event happened 5 times. Distinguish:

| Metric | Question |
|---|---|
| `events_created_total` | How many business events did the producer create? |
| `outbox_pending` | How many events remain unpublished? |
| `deliveries_attempted_total` | Total webhook send attempts? |
| `deliveries_succeeded_total` | How many attempts received ACKs? |
| `deliveries_retried_total` | How many attempts were retries? |
| `inbox_duplicate_total` | How many already-processed event IDs did the consumer see? |
| `business_effects_applied_total` | How many actual business changes applied? |
| `event_lag_seconds` | Valid delta across occurred/received/processed, bounded for clock skew? |
| `schema_validation_failed_total` | How many payloads failed schema checks? |
| `unsupported_event_version_total` | How many unsupported event types/versions arrived? |
| `out_of_order_events_total` | How many events arrived behind a newer version? |
| `sequence_gap_total` | How many gaps occurred within ordered scopes? |
| `dlq_events_total` | How many events were quarantined? |
| `signature_verification_failed_total` | How many webhooks failed authentication? |

Metric names are **illustrative**, not universal standards. Use low-cardinality labels like `eventType`, `schemaVersion`, tenant tier, route, and result code; keep `eventId`, `jobId`, raw URLs, and secrets out of metric labels.

### Tracing Each Delivery

One event keeps one stable ID while each delivery gets its own trace/request ID:

```json
{
  "eventId": "evt_8f76a6d2",
  "deliveryId": "del_992",
  "attemptNumber": 2,
  "eventType": "order.shipped",
  "schemaVersion": "1.0",
  "result": "accepted",
  "elapsedMs": 83
}
```

This is a **delivery log**, not business event content; `attemptNumber` may start at 1 per policy. Separating the two audit streams lets you analyze retry storms without inflating business event counts.

## 31. End-to-End Integration Example

Complete flow from order service to subscriber:

```mermaid
sequenceDiagram
    participant C as API client
    participant O as Order service
    participant DB as DB + outbox
    participant R as Webhook relay
    participant S as Subscriber + inbox
    C->>O: POST /orders/ord_2048/ship
    O->>O: Authenticate, authorize, validate state
    O->>DB: Atomic update order to v18 + event evt_8f76a6d2
    DB-->>O: Commit
    O-->>C: 200 status shipped
    R->>DB: Load outbox event (stable ID)
    DB-->>R: eventId/type/time/version/data
    R->>S: POST webhook + signed timestamp (attempt 1)
    S->>S: Verify signature, parse, claim inbox
    S->>S: Persist event for durable processing
    S--xR: ACK lost over network
    R->>S: POST same eventId (attempt 2)
    S->>S: Event already in inbox; no duplicate effect
    S-->>R: 204 ACK
    S->>S: Apply state with version/sequence policy
    Note over S: If v19 arrives before v18,<br/>handle stale/gap per semantics
```

Note the subscriber-side ordering: when ACKing after durable enqueue, the consumer might **not apply the projection right away**. "Claim inbox" and persisting the work must be atomic by implementation, while the worker applies business state inside a transaction and marks processed safely. Otherwise, you risk both ACKing and losing the event.

### End-to-End Invariants

1. **One domain occurrence → one event identity**, never regenerated on retries.
2. **One event → potentially many deliveries**, each independently authenticated.
3. **One event ID processed at-most-once in business effects**, via inbox and transactions; delivery itself may be at-least-once.
4. **Business operation uniqueness** still guards cases where two distinct event IDs describe one transaction.
5. **Timestamps** describe occurrence/delivery milestones, never replacing sequences.
6. **`schemaVersion`** governs parsing; **`resourceVersion`** governs state application.
7. **Permissions and data** are controlled at producer, subscription, receiver, and resource-read endpoints.

## 32. Testing Contracts and Resilience

A test checking only "webhook returns 200" is insufficient. Verify **identity, timestamps, versions, ordering, retries, and final effects**.

### Test Matrix

| Case | Expected Result |
|---|---|
| Producer emits `order.shipped` | Has valid `eventId`, `source`, `type`, `subject`, `occurredAt`, schema version |
| Event missing required field | Caught by schema validation |
| Timestamp without timezone | Rejected per timestamp contract |
| Event occurred and arrived 10 minutes late | Processed accurately when valid; never uses `receivedAt` as `occurredAt` |
| Two deliveries with same event ID | Single business effect, retry ACKed per policy |
| Same `(source, eventId)` with different payload | Flagged as incident/quarantined, never overwritten |
| Two different event IDs with same `providerTransactionId` | Unique ledger index blocks duplicate business effect |
| Version 19 arrives before version 18 | State-after projection does not regress; delta detects gap |
| Two events with identical timestamp | Order never inferred solely from timestamps |
| Resource v18/v19 sharing schema 1.0 | Parsed by one schema; ordered by resource version |
| Schema v1.1 adds field | Old consumer handles unknown fields per strategy |
| Schema v2 changes field type | Consumer does not misapply v1 parser |
| CloudEvents `specversion=1.0` and dataschema v2 | Never conflates the two versions |
| Structured mode vs. binary mode | Parser reads matching content-type/binding |
| Webhook missing/invalid signature | Rejected before trusting event fields |
| Signature timestamp past window | Replay blocked per policy |
| Retry after 1 hour with fresh signature timestamp | New delivery validates; event ID stays old |
| Inbox worker crashes after claim | Recovers cleanly, no lost event from early ACK |
| Relay crashes after publish before recording ACK | Redelivers same event ID; deduplicated |
| Job completed webhook lost | GET job status still reconciles |
| Job download URL expired | Access denied; event ID does not grant permission |
| Tenant A subscribes to Tenant B events | Unauthorized data never emitted |
| Callback URL points to internal IP | SSRF protection rejects |
| Unknown poison event type | Ignored/quarantined/DLQ'd per policy, no infinite hot retry |
| Huge/deeply nested event payload | Body size/depth budget protects receiver |
| Resource permissions change before processing | Consumer re-checks per policy without data leak |

### Fault Injection

Inject failures at:

1. After domain commit, before outbox write — when sharing a transaction, both must roll back or commit together.
2. After webhook publish, before relay records delivered.
3. After receiver verify, before inbox insert.
4. After inbox insert, before durable enqueue.
5. After ACK, before worker runs.
6. After business transaction commit, before marking inbox processed.
7. When event v19 arrives before v18.
8. When subscription/secret is revoked mid-retry.

**Success criteria** go beyond HTTP statuses: the system must never drop ACKed events, never duplicate business effects, never regress state, and never leak unauthorized data.

## 33. Scenario Exercises

Suppose an order API emits custom events with `eventId`, `source`, `type`, `subject`, `occurredAt`, `schemaVersion`, `resourceVersion`, and `data`. Webhooks are signed, and deliveries carry their own IDs. Consumers maintain a unique inbox keyed by `(source, eventId)`. An export job exposes `jobId` and a status endpoint.

**Question 1.** The same `order.shipped` webhook is sent three times due to timeouts. Should `eventId` stay the same or change? What about `deliveryId`?

**Question 2.** Order `ord_2048` produces `order.shipped` and then `order.delivered`. Should `orderId` be used as `eventId`?

**Question 3.** Two events share identical `occurredAt` yet have `resourceVersion` 18 and 19. Can timestamps pick the newer one?

**Question 4.** The producer emits `schemaVersion: "2.0"` for `resourceVersion` 17 and `schemaVersion: "1.0"` for `resourceVersion` 18. Which event describes the newer state?

**Question 5.** A consumer only has its server-recorded `receivedAt`. Can that be treated as when the business event occurred?

**Question 6.** The first webhook has `X-Webhook-Delivery-ID: del_1` and the retry has `del_2`. Is deduplicating by delivery ID sufficient?

**Question 7.** When the receiver sees an already-processed event ID with a different payload, should it ignore and ACK as a normal duplicate?

**Question 8.** A consumer receives state-after event v19 `delivered` before v18 `shipped`. How should it avoid regressing its projection?

**Question 9.** A consumer receives inventory delta sequence 19 before 18. Can it apply delta 19 right away and drop sequence 18 as stale?

**Question 10.** Does CloudEvents `specversion: "1.0"` mean the event's `data` payload uses schema 1.0?

**Question 11.** A webhook has a valid signature. Can the receiver skip the inbox and tenant checks?

**Question 12.** The producer signs webhooks over raw bytes. The receiver parses JSON, runs `JSON.stringify`, and verifies HMAC on the new string. What can fail?

**Question 13.** The producer retries after 60 minutes, while the receiver only accepts signature timestamps within 5 minutes. How can this work without turning the event into a new occurrence?

**Question 14.** Job `job_72` finishes and emits `evt_export_72_3`. The client wants to download the CSV. Can event ID replace a download token/permission?

**Question 15.** The producer adds an optional field `carrierCode`, while a consumer enforces `additionalProperties: false`. Is the change guaranteed compatible?

**Question 16.** The producer commits order state and crashes before publishing the webhook. Which pattern preserves the publish intent?

**Question 17.** A receiver returns 204 before enqueuing into a non-durable queue and crashes immediately afterward. What is the risk?

**Question 18.** Two different webhook event IDs both describe provider transaction `txn_900`. Does the inbox alone stop two entries in the ledger?

**Question 19.** A partner registers callback `http://169.254.169.254/...`. Should the producer send webhooks there? Why?

**Question 20.** A consumer sees `occurredAt = 08:10:04Z` and `receivedAt = 08:10:03Z`. Does this prove the event arrived before it happened?

### Answers and Explanations

1. **Keep `eventId` the same** because it is the same occurrence; `deliveryId` can change per attempt for tracing.
2. **No.** One order has multiple events; `orderId` identifies the resource, not an occurrence.
3. **No.** Timestamps can tie or lack ordering guarantees. Under the contract, **`resourceVersion` 19 is newer than 18**.
4. **`resourceVersion` 18** is newer in state; `schemaVersion` only describes parser/shape.
5. **No.** `receivedAt` is when the consumer saw the notification; use `occurredAt` with published semantics for business time.
6. **No.** Delivery ID changes on retries. Deduplicate by `(source, eventId)` and guard business effects.
7. **Do not treat as a normal duplicate.** This violates identity/integrity or producer contract; quarantine/alert rather than silently overwriting.
8. Use **`resourceVersion` and compare-and-swap/conditional updates**; for complete state-after events, discard v18 once v19 is applied per policy.
9. **No.** Deltas depend on prior state. Detect the gap, buffer/replay, or resync.
10. **No.** That is the **CloudEvents envelope spec** version; payloads have their own schemas, e.g., via `dataschema` or application fields.
11. **No.** Signatures verify source/content per policy; deduplication, schema checks, and tenant/subscription authorization are still mandatory.
12. **HMAC may fail** due to altered whitespace, key ordering, or encoding. Always verify the **raw body bytes** per the signing contract.
13. Re-sign the **delivery request with a fresh timestamp** while keeping the original `eventId` and logical payload; receiver checks the fresh delivery timestamp and uses its inbox.
14. **No.** Event IDs do not grant permissions. GET job/download APIs must authenticate and authorize; any signed URLs need scope and expiration.
15. **Not guaranteed.** Strict consumer parsers may reject new fields; coordinate forward-compatibility policies and tests.
16. **Transactional outbox**: commit state and event intent in one transaction, then relay asynchronously.
17. The sender believes delivery succeeded while the receiver can **lose the event** on crash. Only ACK after durable persistence or successful processing per contract.
18. **No.** The inbox only tracks event IDs; the ledger needs a unique **provider transaction / business operation ID** to stop double effects.
19. **No.** That is a classic link-local/cloud metadata address posing an **SSRF** risk. Producers must validate/restrict destinations and check DNS/network rules.
20. **No.** Clock skew, timestamp precision/semantics, or uncalibrated clocks explain this. Synchronize clocks and rely on source versions rather than naive timestamp subtraction.

## 34. Checklist for Releasing Event/Webhook Structures

- [ ] Distinguished **job/resource ID**, **event ID**, **request ID**, **delivery ID**, and business operation ID.
- [ ] Event ID stays unchanged across retries and is unique within a published scope, e.g., `source + eventId`.
- [ ] Event `type` is unambiguous and describes **a past fact**, never confused with commands.
- [ ] `subject`/resource ID only describes the target object and never grants access permissions.
- [ ] Envelope separates metadata from `data`; delivery attempts live in appropriate headers/logs.
- [ ] Timestamps use RFC 3339 with explicit timezones, separating `occurredAt` from `publishedAt`/`receivedAt`.
- [ ] Timestamps never substitute for **sequences/versions** in causal ordering.
- [ ] `schemaVersion` is separated from `resourceVersion`/`aggregateSequence` and protocol `specversion`.
- [ ] Consumers know whether events are snapshots, deltas, or references, and the matching gap/out-of-order rules.
- [ ] Event payloads follow versioned schemas; unknown fields/enums/types have explicit compatibility policies.
- [ ] If using CloudEvents, adhere to `id/source/type/specversion` and the chosen HTTP binding.
- [ ] HTTP webhooks define method, Content-Type, headers, signatures, ACK/timeouts, and retry schedules.
- [ ] Webhooks verify raw-body HMAC/signatures, timestamp windows, secret rotation, and tenant mapping.
- [ ] Receivers perform atomic inbox claims and ACK only after processing or durable persistence.
- [ ] Business uniqueness is still enforced when two distinct event IDs represent one transaction.
- [ ] Producers use outboxes to commit events with domain changes and keep event identities stable across retries.
- [ ] Subscribers handle recovery, DLQs, poison events, backoff, and retry-storm prevention.
- [ ] Job-completed webhooks carry job ID/version; status APIs handle reconciliation and authorized artifact downloads.
- [ ] Producers minimize PII in payloads; subscriptions restrict tenants, fields, and event types.
- [ ] Callback URLs enforce SSRF defenses, HTTPS/secrets, timeouts, and response-size caps.
- [ ] Telemetry separates event counts, delivery attempts, duplicates, applied effects, schema errors, lag, and gaps.
- [ ] Tests cover duplicates, out-of-order arrivals, same-ID/different-body conflicts, invalid signatures, and post-ACK crashes.
- [ ] Schema/event-type changes undergo contract testing, phased rollouts, deprecation, and version migrations.

**Conclusion:** Reliable asynchronous notifications require more than `data`. **`eventId`** identifies a single occurrence and must remain stable across redeliveries; **timestamps** must distinguish when events occurred, emitted, and arrived; **`schemaVersion`** helps consumers parse structure, while **`resourceVersion`/sequence** handles out-of-order arrivals. Combined with a consistent envelope, webhook security, inbox/outbox persistence, idempotent processing, subscription authorization, and compatibility contracts, events become a verifiable, scalable, and resilient API communication mechanism.
