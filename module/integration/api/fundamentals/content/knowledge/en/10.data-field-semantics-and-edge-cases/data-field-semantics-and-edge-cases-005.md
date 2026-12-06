# Distinguishing Client-Supplied Time from Server-Recorded Time

## 1. An Event Can Have Multiple Valid Timestamps

A delivery courier uses a mobile app to confirm package delivery. At 15:20, the device has no network, so it stores the event locally. At 15:32, the app reconnects and sends the request. The server receives it at 15:32:03 and finishes processing at 15:32:06.

Question: **Was the delivery time 15:20 or 15:32?** Both can be important, yet they describe **different facts**:

- **15:20**: the time the device or user *reported* that the delivery event occurred.
- **15:32:03**: the time the server received information about the event.
- **15:32:06**: the time server processing completed.

If a system uses a single generic `timestamp` field for all three, business reports, audits, SLAs, and late-arriving data handling easily go wrong. Replacing client-supplied time with server-received time loses real-world activity context. Treating client-supplied time as absolute truth means trusting a clock or payload the server does not control.

In the **Data Field Semantics and Edge Cases** chapter of module `INTEGRATION_API_FUNDAMENTALS`, this lesson helps determine **who records each timestamp, which event it represents, how trustworthy it is, and which decisions may rely on it**. This is part of the API contract covering data, HTTP, security, reliability, and compatibility.

```mermaid
sequenceDiagram
    participant U as User / Device
    participant C as Mobile Client
    participant API as Ingestion API
    participant DB as Database
    participant W as Worker
    U->>C: Delivered at 15:20 (device clock)
    Note over C: Offline: store client-supplied occurredAt
    C->>API: POST event at 15:32
    Note over API: Record receivedAt at chosen intake boundary
    API->>DB: Save event and acceptedAt
    API-->>C: 202 + eventId + timestamps
    DB->>W: Pending job
    W->>DB: Process and record processedAt
```

This diagram is a conceptual example. The exact times of `receivedAt`, `acceptedAt`, and `processedAt` depend on the **measurement points and persistence rules defined by the system**; field names alone do not guarantee accuracy or atomicity.

## 2. Classifying Timestamps by Origin and Meaning

There is no mandatory set of timestamp names across all APIs. The table below lists **recommended naming conventions** to distinguish commonly confused timestamps.

| Illustrative Field | Who Determines It? | Event Described | What Can It Be Used For? |
| --- | --- | --- | --- |
| `clientOccurredAt` or `occurredAt` | Client/device/submitter, unless contract states otherwise | When the source claims the event actually happened | Business timelines, offline UX, event investigation |
| `clientSentAt` | Client | When the client began sending the request per its own clock | Diagnosing send delay, **not** proof of server receipt |
| `serverReceivedAt` | Specified server or gateway | When a server component observed the incoming request/message | Tracking ingestion delay, operational reconciliation |
| `acceptedAt` | Intake-managing server | When the request was accepted under API guarantees | Starting post-acceptance processing latency measurement |
| `createdAt` | Usually resource-owning server/data source | When the resource was created per published rules | Lifecycle history, resource ordering |
| `updatedAt` | Usually resource-owning server/data source | Most recent update recognized by the system | Syncing, supplementary audit, display info |
| `processedAt` | Processing worker/server | When processing completed under a specific definition | Processing latency, operations, SLA |
| `publishedAt` | Event producer or relay | When an event was published to a transport channel | Measuring publish/relay lag |
| `effectiveAt` | Business logic or authoritative system | When a rule, price, contract, or state **takes effect** | Legal/business validity per policy |
| `expiresAt` | System/policy mechanism | When a condition or entitlement stops being valid | TTL, token/quote expiry, usage deadline |

**Note:** `occurredAt` in an event emitted by an internal system can also be a **server-recorded authoritative timestamp**, not always client-entered. What matters is **documented origin**, not guessing from the field name.

### 2.1. Do Not Equate Resource Creation Time with Event Occurrence Time

A delivery order is created in the system at 10:00 on Nov 27, actually delivered at 15:20, and the delivery confirmation syncs at 15:32. Three timestamps could be:

```json
{
  "deliveryId": "DEL-1042",
  "createdAt": "2026-11-27T03:00:00Z",
  "clientOccurredAt": "2026-11-27T15:20:00+07:00",
  "serverReceivedAt": "2026-11-27T08:32:03Z"
}
```

`createdAt` belongs to the **resource lifecycle**, `clientOccurredAt` belongs to **real-world activity as reported by the source**, and `serverReceivedAt` belongs to **data ingestion**. If a report uses `createdAt` to calculate delivery time, the bug stems not from ISO 8601 formatting but from **wrong field semantics**.

### 2.2. A Timestamp May Not Exist

An older device may not record event time; a historical batch import may lack evidence of original occurrence time. In such cases:

- `clientOccurredAt` can be published as **optional** and omitted, if business rules permit.
- The server **must not silently populate `serverReceivedAt` into `clientOccurredAt`** as if both were equivalent.
- If an approximation is required, use separate fields and metadata such as `estimatedOccurredAt`, `timeSource: "estimated"`, or `timeConfidence` per contract.

Missing information is an actual data state; it does not automatically become the current time.

## 3. Separating Event Time, Receive Time, and Processing Time

In an integration pipeline:

```text
Event occurs ---> Client records ---> Client sends request
     |                                    |
     |                               Server receives
     |                                    |
     |                               Persist / accepted
     |                                    |
     |                               Queue / Retry
     |                                    |
     |                               Worker finishes
     v                                    v
event time                          processing time
```

Sample data:

```json
{
  "eventId": "evt-mobile-57",
  "clientOccurredAt": "2026-11-27T15:20:00+07:00",
  "clientSentAt": "2026-11-27T15:31:58+07:00",
  "serverReceivedAt": "2026-11-27T08:32:03Z",
  "acceptedAt": "2026-11-27T08:32:04Z",
  "processedAt": "2026-11-27T08:32:06Z"
}
```

Expressed in UTC (assuming accurate clocks):

- `clientOccurredAt` = `08:20:00Z`;
- `clientSentAt` = `08:31:58Z`;
- `serverReceivedAt` = `08:32:03Z`;
- `acceptedAt` = `08:32:04Z`;
- `processedAt` = `08:32:06Z`.

From this we can estimate the **delay from when the client believes the event occurred to when the server received it** as 12 minutes and 3 seconds. However, this is an **estimated** delay, as the client timestamp may be skewed. The interval between `serverReceivedAt` and `processedAt` is 3 seconds in the example, yet depends on **whether the different server clocks measuring them are sufficiently synchronized**.

### 3.1. Do Not Infer Network Time by Subtracting Two Clocks

If a client sends `clientSentAt=08:31:58Z` and the server records `receivedAt=08:32:03Z`, subtracting to get 5 seconds **is not necessarily network latency**. That span can include client queue wait, DNS/TCP/TLS, gateway, proxies, and **clock skew**. Comparing two independent clocks can yield clock skew larger than actual transit time.

To measure execution time within **one process**, use the platform's monotonic/performance timer rather than subtracting `Date.now()` and assuming no clock adjustments occur. When measuring across multiple machines, use tracing/timestamps with clear origins and acceptable error margins.

## 4. Client and Server Clocks Are Never Guaranteed Identical

Clients may be browsers, phones, POS terminals, sensors, partner servers, or batch jobs. Each source has **its own clock**, which may be manually altered, in the wrong timezone, unsynchronized, or misconfigured.

| Skew Source | Example | Risk |
| --- | --- | --- |
| Manually adjusted device clock | User sets phone 15 minutes fast. | Events appear from the “future” relative to server. |
| NTP or time sync failure | Server A runs 2 seconds ahead of server B. | Misordered events; negative durations between nodes. |
| App offline for hours | Event occurred at 09:00 but sent at 14:00. | Server receives late; reports grouped by receive date skew. |
| Roaming or timezone switch | Order created in Hanoi, processed in London. | Filtering/sorting errors if local time is stored without offset. |
| DST in regions with summer time | `02:30` may not exist or may repeat twice. | Appointments and business deadlines shift. |
| Differing serialization libraries | Client sends epoch seconds; backend reads epoch milliseconds. | Off by tens of thousands of years. |
| Differing precisions | App sends seconds; DB stores microseconds. | Equality checks, version updates, or pagination break. |

NTP and time synchronization services limit drift, yet **do not turn every timestamp into an absolute global total order**. When a distributed system requires strict business ordering, add **versions, sequences, causal IDs, or transaction ordering** instead of relying solely on `createdAt`.

### 4.1. Server Timestamps Also Need a Defined Recording Point

“Server-recorded” does not mean every system assigns the field at the exact same moment:

- Gateway receives the request at 08:32:03, while the API worker sees it at 08:32:04.
- The app constructs an object's `createdAt` before database write; transaction commits at 08:32:05.
- In some databases, time functions evaluate at **transaction start**, per statement, or per wall clock depending on DBMS and function.
- An event is written to the outbox on commit, yet the relay publishes it to the broker tens of seconds later.

Thus, if the contract states `acceptedAt` is when **the server durably persisted the request**, code must not assign it upon request arrival and return `202` before saving anything. If the contract defines `receivedAt` as **when the gateway observed the request**, it cannot be interpreted as database commit time.

## 5. Time Representations: RFC 3339, Offsets, UTC, and Time Zones

Formatting only answers **how to write the time**. Field semantics must still be explained separately.

### 5.1. Timestamps with Offsets

For a specific point in time (*instant*), JSON APIs commonly use **RFC 3339**-compatible strings, e.g.:

```json
{
  "clientOccurredAt": "2026-11-27T15:20:00+07:00",
  "serverReceivedAt": "2026-11-27T08:32:03Z"
}
```

Here:

- `T` separates date and time;
- `+07:00` is the time offset from UTC in the string;
- `Z` denotes UTC offset 0;
- `2026-11-27T15:20:00+07:00` equals `2026-11-27T08:20:00Z`.

**Note:** `+07:00` is an **offset**, not an IANA timezone identifier like `Asia/Ho_Chi_Minh`. For future scheduled events, a current offset does not describe seasonal DST changes in every region.

### 5.2. Offsetless Timestamps Cause Ambiguity

```json
{"occurredAt":"2026-11-27T15:20:00"}
```

This could be device local time, server time, or a “naive” value. If an API needs to represent a **global instant**, it should not accept strings lacking timezone/offset information without explicit conversion rules. Never guess client timezone from IP, browser locale, or server location.

When the business rule is “opens at 09:00 daily in Hanoi”, that is **zoned calendar time**, not simply an immutable instant. An appropriate model may store:

```json
{
  "localTime": "09:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

For DST-observing regions, store the IANA zone and policies for **nonexistent/ambiguous** times when computing future schedules. Do not convert every recurring schedule into a single UTC timestamp and treat that as the entire schedule rule.

### 5.3. Epoch Seconds and Milliseconds

Some APIs use integer Unix timestamps:

```json
{
  "epochSeconds": 1795767600,
  "epochMilliseconds": 1795767600000
}
```

Both values here illustrate the **same instant in different units**. They carry no timezone because the epoch defines the origin; clients must know the exact unit. Do not name a field `timestamp` without specifying seconds, milliseconds, or microseconds.

For JSON/JavaScript, watch out for `Number` precision limits when handling very large integers, especially if data uses microseconds or nanoseconds since epoch. For high precision, the API may choose RFC 3339 strings with fractional seconds or another explicitly specified representation.

### 5.4. Precision and Comparison

```text
2026-11-27T08:32:03Z
2026-11-27T08:32:03.123Z
2026-11-27T08:32:03.123456Z
```

Precision of **display strings**, **measuring clocks**, **storage engines**, and **business events** can differ. If consumers compare strings directly, two representations of the same instant with different offsets or fractional digits will compare unequal. Parse into an appropriate instant type and compare chronologically; for stable pagination, add an ID or sequence tie-breaker to resolve identical timestamps.

## 6. API Contract: Ingesting Events from Offline Clients

Suppose a delivery app needs to send a “delivery completed” event. **The client is permitted to declare the observed time, but has no authority to choose server receive or audit trail timestamps**.

### 6.1. Request

```http
POST /v1/delivery-events HTTP/1.1
Host: deliveries.example.org
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: device-17-event-57

{
  "eventId": "evt-mobile-57",
  "deliveryId": "DEL-1042",
  "eventType": "DELIVERED",
  "clientOccurredAt": "2026-11-27T15:20:00+07:00",
  "deviceId": "device-17",
  "source": "mobile-offline"
}
```

`clientOccurredAt` is a **source-attributed declaration**. `eventId` can help detect the same event resent; `Idempotency-Key` has scope and TTL per contract to deduplicate HTTP retries. These two identifiers may correlate but are not automatically synonymous. `deviceId` from the payload must be **bound to an authenticated identity**, not blindly trusted as proof of a genuine device.

### 6.2. Response After Server Accepts Under Its Guarantees

```http
HTTP/1.1 202 Accepted
Location: /v1/delivery-events/EV-873
Content-Type: application/json

{
  "id": "EV-873",
  "eventId": "evt-mobile-57",
  "clientOccurredAt": "2026-11-27T15:20:00+07:00",
  "serverReceivedAt": "2026-11-27T08:32:03Z",
  "acceptedAt": "2026-11-27T08:32:04Z",
  "status": "queued"
}
```

This is a **design pattern**, not a mandatory HTTP format. `202 Accepted` means the request was accepted for processing, though the job may still fail later. If the API guarantees the event is durably persisted before returning `202`, implement appropriately (e.g., saving a job record/outbox safely). `Location` here is a convention pointing to a tracking resource, not an automatic HTTP guarantee that processing is finished.

### 6.3. Resource After Processing

```http
GET /v1/delivery-events/EV-873 HTTP/1.1
Host: deliveries.example.org
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "EV-873",
  "deliveryId": "DEL-1042",
  "clientOccurredAt": "2026-11-27T15:20:00+07:00",
  "serverReceivedAt": "2026-11-27T08:32:03Z",
  "acceptedAt": "2026-11-27T08:32:04Z",
  "processedAt": "2026-11-27T08:32:06Z",
  "status": "completed"
}
```

HTTP `200` on GET only indicates **reading the resource succeeded**; the `status` field describes business processing. Even when a job is `failed`, the API may still return `200` with `"status":"failed"` in the job resource so the client learns the final outcome.

## 7. Who Has Authority to Write Each Timestamp?

An API may need client-supplied fields, yet **must not let clients update server-managed fields** unless the contract defines an audited edit operation.

| Field | Who Is Authorized to Supply It | Notes |
| --- | --- | --- |
| `clientOccurredAt` | Client authorized to submit events | Validate syntax and time bounds; tag source and confidence level. |
| `clientSentAt` | Client | Diagnostic metadata; never treat as a server timestamp. |
| `serverReceivedAt` | Server at defined boundary | Never take from request body or allow client override. |
| `acceptedAt` | Intake system | Corresponds to committed acceptance point, potentially after durable persistence. |
| `createdAt`/`updatedAt` | Resource owner or data system | Define assignment moment and edit permissions. |
| `processedAt` | Processing component | Present only once corresponding processing state is recorded. |
| `effectiveAt` | Business policy or authoritative party | May allow controlled input; do not blindly trust client clocks. |

### 7.1. Prevent Mass Assignment

Example payload clients must never be allowed to dictate:

```json
{
  "deliveryId": "DEL-1042",
  "status": "DELIVERED",
  "serverReceivedAt": "2020-01-01T00:00:00Z",
  "processedAt": "2020-01-01T00:00:01Z"
}
```

If a DTO/ORM maps every field straight to the database, clients can forge processing history or bypass controls. **Separate request DTOs from resource/audit models**, assign server-owned fields at trusted boundaries, and reject or ignore out-of-contract fields under an explicit policy. Where high assurance is needed, **rejecting forbidden fields** helps detect non-compliant clients rather than silently ignoring them.

### 7.2. Server Clock Does Not Guarantee Business Source of Truth

For payment transactions, the time the payment gateway confirms capture can be the **authoritative source for the financial event**. The store server only learns of it upon receiving the webhook; both values must be stored separately:

```json
{
  "paymentId": "PAY-918",
  "providerCapturedAt": "2026-11-27T08:10:12Z",
  "webhookReceivedAt": "2026-11-27T08:10:17Z",
  "reconciledAt": "2026-11-27T08:11:00Z"
}
```

`providerCapturedAt` is **declared by the authoritative payment system**, not merely a user device; the server must still verify webhook authenticity/signatures and reconcile. “Client” and “server” only describe roles in a single HTTP request; a partner server can act as the HTTP client while still being the **more authoritative business source** for events it owns.

## 8. Validation: Syntactically Valid Does Not Mean Business Valid

Accepting a string that parses as a time is only the first step. APIs must consider **clock skew, late events, future events, business rules, and spoofing risks**.

### 8.1. Checks to Consider

1. **Schema/format**: is it an RFC 3339 string or published format? Does it include offset/UTC if the field is an instant?
2. **Value range**: can the system handle dates far in the past or future? Limits should not rely solely on parser capability.
3. **Future skew allowance**: permit clock skew within business bounds. If too far in the future, reject, flag, or route to manual review per policy.
4. **Late arrival**: are late-arriving events valid? Offline apps often need to accept older events within a window or route them to dedicated handling.
5. **Temporal context**: did the event occur before order creation, after cancellation, or outside work shifts? Are there legitimate exceptions to record?
6. **Authority and source**: who is allowed to supply the timestamp; is there source evidence or only self-reporting? A client clock cannot replace business evidence.
7. **Idempotency and ordering**: has the event already arrived, is it an amendment, or is it a new event? Timestamps alone cannot determine duplicates.

**Illustrative policy only**:

```text
If clientOccurredAt > serverReceivedAt + 10 minutes:
  -> flag clock_skew_suspected or reject depending on business type

If serverReceivedAt - clientOccurredAt > 7 days:
  -> route to late_event_review workflow or handle per offline policy
```

Thresholds of **10 minutes and 7 days are neither HTTP standards nor universal recommendations**; they must derive from business requirements, device characteristics, source trust, and retention policies. For healthcare, financial, legal, or audit data, handling may be stricter.

### 8.2. Do Not Silently Rewrite “Unreasonable” Timestamps to Now

If `clientOccurredAt` is 3 days behind, overwriting it with `serverReceivedAt` destroys original information and makes the data look timely. A safer option when policy allows:

```json
{
  "clientOccurredAt": "2026-11-24T10:00:00Z",
  "serverReceivedAt": "2026-11-27T08:32:03Z",
  "timeQuality": "late-arrival",
  "validationWarnings": ["OCCURRED_AT_OLDER_THAN_EXPECTED"]
}
```

Preserving source data and **explicitly recording warnings** aids reconciliation and investigation. For sources unauthorized to alter history, the server should reject the request or require a separate amendment operation rather than invisibly rewriting values.

## 9. Offline Behavior, Retries, and Per-Attempt Timestamps

An event may be sent multiple times due to network drops. Distinguish:

- **`clientOccurredAt`**: when the event was reported to have happened; should remain stable across retries of the **same event**.
- **`clientSentAt`**: can differ per send attempt; if used for telemetry, pair with an `attemptId` to identify each attempt.
- **`serverReceivedAt`**: if describing each arriving network request, each receipt can carry a new timestamp.
- **`acceptedAt`** of the **unique business event/resource**: can retain the timestamp of first successful acceptance, if defined so by the contract.
- **`processedAt`**: when business processing completed; define whether replay or reprocessing overwrites it.

Example:

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API
    participant DB as Store
    C->>API: POST eventId=E-57, occurredAt=T0, key=K
    API->>DB: Save event E-57 + acceptedAt=T1
    DB-->>API: Commit
    API--xC: Response lost
    Note over C: Retry with same eventId/key
    C->>API: POST eventId=E-57, occurredAt=T0, key=K
    API->>DB: Look up E-57 / K
    DB-->>API: Event already recorded
    API-->>C: Return resource with acceptedAt=T1 per contract
```

If designed so `createdAt` or `acceptedAt` changes on every retry, consumers may assume a new event happened and corrupt reports. Conversely, do not overwrite `serverReceivedAt` of a **retry request** with the first receipt time if the field is defined per HTTP attempt. You can store **`firstReceivedAt`**, **`lastReceivedAt`**, and `attemptCount` separately for operations.

### 9.1. IDs, Timestamps, and Uniqueness Are Three Separate Concerns

Two events can happen in the same millisecond; one event can be resent hours later. Therefore, **never use a bare timestamp as a unique identifier**. Use `eventId`, `businessOperationId`, an idempotency key, or a composite key with defined scope and storage constraints.

## 10. Late-Arriving, Out-of-Order Events, and Data Synchronization

A system receives inventory or order status updates from multiple sources:

```text
08:10Z  OrderCreated(orderId=O-1, version=1)
08:11Z  OrderPaid(orderId=O-1, version=2)
08:12Z  OrderCancelled(orderId=O-1, version=3)
```

Due to network delays, queues, or retries, a consumer might receive **version 3 before version 2**. Updating state purely by receive time could revert an order back to `paid` after cancellation. Relying solely on `clientOccurredAt` when source clocks are skewed can likewise yield wrong ordering.

Solutions depend on requirements:

- **Aggregate version/sequence:** each event carries an entity version number to ignore stale events or detect gaps.
- **Ordering key/partition by resource ID:** leverage ordering guarantees only within the scope the broker actually provides.
- **Deduplication by event ID:** process redelivered messages without duplicating side effects.
- **Reconciliation/snapshot:** query authoritative state when events arrive late, missing, or out of order.
- **Conflict rules:** use timestamp-based “last write wins” only when clock reliability and semantics permit; it is generally unsuitable for critical business state transitions.

### 10.1. Event Time Differs from Processing Time in Analytics

In stream processing, *event time* is when an event was reported to occur at the source, while *processing time* is when the system processes the record. A report of “orders between 15:00 and 16:00” can:

- Use `clientOccurredAt` to bucket events into the **reported occurrence** window.
- Use `serverReceivedAt` to measure **received volume** and lag.
- Use `processedAt` to measure **processing duration**.

With offline events, event-time metrics can be **backfilled after a time window closes**. Concepts like *watermarks* or *allowed lateness* help stream processors decide how to handle late data. These concepts depend on analytics software/architecture, not built-in features of every HTTP API.

### 10.2. “Arriving Later” Does Not Mean “Happening Later”

A key principle:

> **Receive order, event occurrence order, and business authorization order are three things that can differ.**

Without sequence counters, versions, or additional business rules, timestamps from different machines are usually insufficient to reliably reconstruct causal order.

## 11. `createdAt`, `updatedAt`, and Change History

A resource might have:

```json
{
  "id": "ORD-1042",
  "createdAt": "2026-11-27T08:00:00Z",
  "updatedAt": "2026-11-27T08:20:00Z",
  "status": "paid"
}
```

Publish explicitly:

- Is `createdAt` **resource creation time** or **creation transaction commit time**? If it is request receipt time, the name should reflect that.
- Does `updatedAt` change on every database write, only on business changes, or only when specific fields change?
- Does an idempotent retry that makes no change update `updatedAt`?
- Does a background job modifying the resource increment `version` and `updatedAt`?
- Is state transition history stored separately instead of keeping only the latest update timestamp?

### 11.1. Why Syncing Solely by `updatedAt` Fails

Suppose multiple records share the exact same `updatedAt` to the millisecond. A client polling `GET /orders?updatedAfter=08:20:00Z` with a **strict greater-than** comparison can miss a second record sharing the exact checkpoint timestamp. Using **greater-than-or-equal** can cause duplicate reads.

Solutions:

1. Use a **stable cursor** (or a deterministically ordered `(updatedAt, id)` tuple) and proper pagination.
2. Specify `>` vs `>=`, precision, and timestamp timezone.
3. Deduplicate repeated events/records by ID.
4. Consider change feeds, sequences, or versions instead of scanning `updatedAt` when strict zero-loss change capture is required.

Similarly, `updatedAt` is insufficient evidence for audit history: it shows only the **latest timestamp**. Critical transactions may require an append-only audit log recording who changed what, before/after values, reason, and a timestamp recorded by a trusted source.

## 12. Effective Time and Recorded Time Are Two Separate Axes

In finance, pricing, and contracts, we may need to distinguish:

- **Valid/effective time:** when an event, price, or rule **takes effect in business terms**.
- **Transaction/recorded time:** when the system **recorded knowledge of that information**.

Example: on Nov 27, staff enter a pricing decision **effective from Nov 25**:

```json
{
  "productId": "SKU-01",
  "newPrice": 175000,
  "currency": "VND",
  "effectiveAt": "2026-11-25T00:00:00+07:00",
  "recordedAt": "2026-11-27T09:00:00Z",
  "recordedBy": "authorized-pricing-system"
}
```

`recordedAt` cannot be replaced with `effectiveAt`: the system only learned of the decision on Nov 27 even though the rule took effect on Nov 25. In a bitemporal model, these two axes answer:

- “Based on **currently known** information, what price was effective on Nov 26?”
- “On Nov 26, what price did the system **already know**?”

This design is more complex than a single `timestamp` table column, yet essential for retroactive adjustments, reconciliation, or auditing. Retroactive requests require **authorization and immutable logs**; clients must never arbitrarily backdate `effectiveAt` to bypass business rules.

## 13. Security and Evidence: A Timestamp Alone Proves Nothing

A time string sent in JSON is not proof that something happened at that moment. A client can:

- Alter its clock or app to claim a different time.
- Replay an old request or alter its payload.
- Modify `clientOccurredAt` to evade deadlines, refund windows, or quotas.
- Spoof a device if the server trusts `deviceId` in the body without verification.

Therefore:

1. **Authenticate the source:** verify tokens, signatures, or mTLS per policy; never trust identity solely from payload strings.
2. **Enforce business authorization:** is the user allowed to declare/edit delivery times, timecards, payments, or effective dates?
3. **Protect integrity:** if signing payloads, include timestamps in the signed content when needed; a signature verifies **who signed the data**, not that the signer's clock is accurate.
4. **Prevent replay:** use tokens, nonces, event IDs, or scoped idempotency with appropriate TTL; a valid signature does not mean a message wasn't already processed.
5. **Maintain audit trails:** retain server-recorded timestamps and edit history rather than silently overwriting original data.
6. **Protect privacy:** precise timestamps combined with location, device ID, and activity logs can reveal personal behavior; limit collection, retention, and read access.

### 13.1. Timestamps in Webhook Signatures and Token Lifetimes

A webhook system may sign the body alongside a timestamp and require the receiver to check that drift stays within a threshold. Timestamps here serve **replay mitigation**, not guaranteed business occurrence time. Receivers must distinguish the **signature verification timestamp** from `event.occurredAt` inside the payload.

If server and client clocks drift too far apart, valid requests may be rejected. Policies need clock synchronization, reasonable tolerance, and operational procedures—**not** disabling timestamp checks altogether.

## 14. Performance, SLAs, and Observability Using the Right Timestamp

Choose timestamps **aligned with what each metric measures**:

| Metric | Typical Timestamps Needed | Interpretation Caveat |
| --- | --- | --- |
| Delay from declared event to server receipt | `serverReceivedAt - clientOccurredAt` | Affected by client clocks and offline time; not network RTT. |
| Post-acceptance processing duration | `processedAt - acceptedAt` | Know which clocks recorded each timestamp and their skew. |
| Time spent in queue | `dequeuedAt - enqueuedAt` | Queues may replay/retry; does definition include retry attempts? |
| Event time in business reports | `clientOccurredAt` or another authoritative time | May be self-reported; requires data-quality tracking. |
| Published data freshness | Authoritative update timestamp vs read time | Cannot rely solely on when the HTTP response was sent. |
| Request processing SLA | Start/completion milestones **per SLA contract** | Do not use client timestamps if SLA starts at server acceptance. |

In distributed tracing, each span records timestamps from its host node; clock skew across nodes can make durations look confusing. Correlation IDs, synchronized clocks, in-process monotonic duration timers, and tracking skew/queue lag improve diagnostics.

**Operational practice:** alert when `clientOccurredAt` significantly leads `serverReceivedAt` (future skew), when ingestion delay spikes, when events arrive excessively late, or when `processedAt` precedes `acceptedAt` beyond acceptable skew. Investigate the source before assuming spoofing or system failure.

## 15. Describing Temporal Contracts in OpenAPI 3.1

OpenAPI can describe timestamp fields with schemas, yet **data-type descriptions do not replace origin and semantic documentation**.

```yaml
openapi: 3.1.0
info:
  title: Delivery Events API
  version: 1.0.0
servers:
  - url: https://deliveries.example.org/v1
paths:
  /delivery-events:
    post:
      summary: Ingest delivery event
      description: >
        clientOccurredAt is the time the client declares the event occurred.
        Server records serverReceivedAt and acceptedAt independently.
        The same eventId does not create a duplicate event on retry
        within the published deduplication contract.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/DeliveryEventInput"
      responses:
        "202":
          description: Event accepted for processing; completion not yet guaranteed
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/DeliveryEventReceipt"
        "400":
          description: Invalid timestamp format or invalid request data
        "409":
          description: Conflicting eventId or business state
components:
  schemas:
    DeliveryEventInput:
      type: object
      additionalProperties: false
      required: [eventId, deliveryId, eventType, clientOccurredAt]
      properties:
        eventId:
          type: string
        deliveryId:
          type: string
        eventType:
          type: string
          enum: [DELIVERED, DELIVERY_FAILED]
        clientOccurredAt:
          type: string
          format: date-time
          description: >
            RFC 3339 timestamp with offset; supplied by client/sender.
            May arrive late; not the server request receipt time.
    DeliveryEventReceipt:
      type: object
      required: [id, eventId, clientOccurredAt, serverReceivedAt, acceptedAt, status]
      properties:
        id:
          type: string
        eventId:
          type: string
        clientOccurredAt:
          type: string
          format: date-time
        serverReceivedAt:
          type: string
          format: date-time
          readOnly: true
        acceptedAt:
          type: string
          format: date-time
          readOnly: true
        status:
          type: string
          enum: [queued, processing, completed, failed]
```

`format: date-time` describes an RFC 3339 date-time string in the JSON Schema/OpenAPI ecosystem. Rules such as “not more than 10 minutes in the future”, “offline permitted up to 7 days”, and “which milestone marks commit” **are not fully enforced by `format` alone**: state them in `description`, business logic, and server tests. `readOnly: true` documents server-owned fields in schemas and tooling, yet the API must still enforce **rejecting client overrides**.

### 15.1. Example Temporal Validation Error Response

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://deliveries.example.org/problems/invalid-event-time",
  "title": "Event time not accepted",
  "status": 422,
  "code": "EVENT_TIME_OUT_OF_RANGE",
  "detail": "Event time exceeds the published business limits."
}
```

`code` is an API-specific extension field; HTTP status, problem `type`, and time policy must be consistent. Avoid exposing overly precise server clock details if doing so undermines application security policies.

## 16. Client and Server Practices: Avoiding Incorrect Conversions

### 16.1. Clients Sending Instants with Offset or UTC

In JavaScript, `Date.prototype.toISOString()` returns a UTC string with `Z`:

```javascript
const occurredAt = new Date(); // Reflects device clock only
const event = {
  eventId: "evt-mobile-57",
  deliveryId: "DEL-1042",
  eventType: "DELIVERED",
  clientOccurredAt: occurredAt.toISOString()
};
```

This example fits an event **just observed by the device**. If the client is offline, **capture `occurredAt` immediately when the event occurs**, rather than calling `new Date()` again when resending, which would overwrite the event time. If the time came from user input, validate its semantics and timezone before converting to an instant.

### 16.2. Server Never Uses Client-Supplied Time as `createdAt`

API-layer pseudocode:

```typescript
async function acceptDeliveryEvent(input: DeliveryEventInput, auth: AuthContext) {
  authorizeDelivery(auth, input.deliveryId);

  const occurred = parseRfc3339Instant(input.clientOccurredAt);
  validateBusinessTime(occurred, /* event policy */);

  return database.transaction(async (tx) => {
    // Ensure dedup by (tenant, eventId), backed by a unique constraint.
    const existing = await tx.findByTenantAndEventId(auth.tenantId, input.eventId);
    if (existing) return existing; // Do not alter acceptedAt of the original event.

    const receivedAt = trustedServerClock.instant();
    const entity = await tx.insertDeliveryEvent({
      tenantId: auth.tenantId,
      eventId: input.eventId,
      deliveryId: input.deliveryId,
      clientOccurredAt: occurred,
      serverReceivedAt: receivedAt,
      acceptedAt: receivedAt, // Illustrative only; pick capture point per actual contract.
      status: "queued"
    });
    await tx.insertOutboxEvent(entity.id);
    return entity;
  });
}
```

**This is explanatory pseudocode, not production implementation.** A race condition exists if two transactions both run `find` before either commits: a **unique constraint + atomic conflict handling** is required. Assigning `receivedAt` inside the transaction as shown reflects transaction-processing time, **not necessarily when the HTTP request entered the gateway**; if the contract defines it otherwise, capture the timestamp at the exact boundary and pass it in a controlled manner. Adding an outbox reduces the risk of committing data without notifying workers, though relays/consumers can still encounter duplicates and need idempotency.

### 16.3. Temporal Data Types in Databases

- Choose **instant/timezone-aware** database types appropriately; avoid mixing timezone-naive timestamps into UTC values without explicit rules.
- Some databases store normalized instants **without retaining the source timezone name**; if you need to reconstruct local wall-clock time, store the zone ID/offset separately.
- Define fractional precision and rounding/truncation; do not assume every DBMS and driver preserves nanoseconds.
- For recurring schedules, store **local date/time + IANA time zone + DST policy**, not just a UTC `createdAt`.
- Migrations from legacy time strings/numbers must identify whether the source is seconds, milliseconds, UTC, or local time before converting.

## 17. Case Study: Daily Delivery Metrics Shifted by Date

### 17.1. Incident

A daily aggregation job runs:

```sql
SELECT date(server_received_at), count(*)
FROM delivery_events
GROUP BY date(server_received_at);
```

Many couriers work offline late in the day and sync the next morning. The report for “packages **delivered today**” attributes these packages to the following day, while the report for “events **received by server today**” may still be accurate by its own definition.

### 17.2. Analysis

The error lies in **which question is asked and which timestamp is chosen**, not necessarily in storage or HTTP. One dataset requires two distinct metrics:

1. **Packages reported delivered on local business date**: based on `clientOccurredAt`, converted to the calendar date in the defined business timezone, accounting for late-arriving events.
2. **Events received by the system on date**: based on `serverReceivedAt` and the corresponding reporting timezone.

For legally or financially binding figures, add corroborating evidence and client-timestamp trust checks; device-reported times cannot be treated as unverified truth.

### 17.3. Redesign

- Store both `clientOccurredAt` and `serverReceivedAt` without overwriting either.
- Attach reporting timezones and clearly document which region defines “day”.
- Support updating event-time metrics as late data arrives (or mark metrics as provisional).
- Monitor ingestion delay, client clock skew rate, and flagged suspicious events.
- Retain event IDs, authenticated device/source identity, and edit history for reconciliation.
- Separate API operational metrics from business metrics on dashboards.

**Expected outcome:** reports no longer conflate “delivered today” with “synced today”, while keeping client timestamp quality transparent.

## 18. Practice Exercises

**Exercise 1 — Two timestamps.** Client records `clientOccurredAt=2026-11-27T15:20:00+07:00`; server receives at `2026-11-27T08:32:03Z`. Are both the same instant? What is the gap based on available data?

**Exercise 2 — Offline operation.** Warehouse staff scan items at 09:00 and upload at 13:00. If a report needs scans by working hour, which timestamp should it use? Should server receive time also be stored?

**Exercise 3 — Deadline manipulation.** An app sends a refund request with a device-set `requestedAt` before the deadline, while the server receives it after the deadline. Should `requestedAt` be trusted to grant the refund? Propose a rule.

**Exercise 4 — Clock discrepancy.** `clientOccurredAt=2026-11-27T09:00:00Z` while `serverReceivedAt=2026-11-27T08:55:00Z`. What are possible explanations? How should it be handled?

**Exercise 5 — Duplicate event.** An event is sent twice because the `202` response was lost. Should `acceptedAt` update to the second request's receipt time? How do you know it is an old event?

**Exercise 6 — Event ordering.** Consumer receives `OrderCancelled(version=3)` before `OrderPaid(version=2)`. Is it safe to update state by receive time? What additional fields are needed?

**Exercise 7 — Format mismatch.** One service sends `"2026-11-27T15:20:00"` and another sends `1795767600000`, both named `timestamp`. What risks arise? How should the contract fix this?

**Exercise 8 — Server-only fields.** An API receives `{"clientOccurredAt":"...","serverReceivedAt":"2020-01-01T00:00:00Z"}`. What should the provider do with `serverReceivedAt`, which is not part of the request schema?

**Exercise 9 — `updatedAt` for syncing.** Two records change in the same millisecond, and a client fetches records with `updatedAt > lastCheckpoint`. Is there a risk of skipping records? How to avoid it?

**Exercise 10 — Bitemporal model.** A price is entered on Nov 27 effective from Nov 25. What are the two timestamps to store? How do they answer two different questions?

<details>
<summary>Suggested Answers</summary>

1. No. `15:20+07` equals `08:20Z`. Server received at `08:32:03Z`, so the observed gap is 12 minutes 3 seconds; do not assume this is network latency because client clocks can skew and the client may have been offline.
2. Use the device-recorded scan time for business bucketing, paired with source/clock validation and late-data handling. Still store server receive time for ingestion SLAs and reconciliation.
3. Do not trust automatically. Deadlines should rely on an authoritative system's recorded time or specific evidence rules; client time is only a claim and may be reviewed under controlled policy.
4. Possible causes: fast client clock, slow server clock, intentionally future-dated data, or wrong source. Validate against published tolerance; keep the original timestamp, flag as suspicious, or reject if policy is violated.
5. `acceptedAt` of a unique event should remain stable per contract from first acceptance; each HTTP attempt can have its own `receivedAt`. Deduplicate by `eventId`/idempotency key with scope, unique constraint, and race handling.
6. No. Require aggregate version/sequence, gap handling, deduplication, and business state logic; receive timestamps do not guarantee occurrence order.
7. The first string lacks an offset; the integer lacks a unit, causing timezone and seconds/milliseconds errors. Use semantically named fields, RFC 3339 with offset/UTC or epoch with published unit; validate against schema.
8. Server must never let clients override server-owned fields; reject forbidden fields under strict validation or ignore under a transparent policy, then assign server timestamps at trusted boundaries.
9. Yes. If a checkpoint uses `>` on finite-precision timestamps, records sharing the same timestamp can be missed. Use stable cursors, `(updatedAt, id)` tuples, versions, or change feeds, and deduplicate by ID.
10. `effectiveAt`/valid time is when the price takes effect (Nov 25); `recordedAt`/transaction time is when the system recorded the decision (Nov 27). This distinguishes “what price was effective on Nov 26 given current knowledge” from “what price the system knew on Nov 26”.

</details>

## 19. Temporal Field Design Checklist

1. **Name and meaning:** does the field mean event occurred, request sent, server received, transaction committed, processing finished, or effective time?
2. **Origin:** did client, device, server, gateway, database, or an authoritative partner system issue the timestamp?
3. **Trustworthiness:** is this timestamp self-reported, signed, independently evidenced, or a server-recorded observation?
4. **Format:** use RFC 3339 with offset/UTC for instants, or date/local time + timezone for calendars; state units if using epochs?
5. **Precision:** seconds, milliseconds, microseconds; do serialization, database, and drivers preserve that precision?
6. **Missing data:** how are omitted fields, `null`, estimated times, or unknown times represented?
7. **Validation:** are future/past bounds, clock skew, late arrival, DST, edit permissions, and error policies documented?
8. **Retries:** which event timestamps stay stable across retries, which attempt timestamps change, and what key deduplicates?
9. **Ordering:** are event versions, sequences, causal IDs, watermarks, or reconciliation needed?
10. **Audit and security:** are server-owned fields protected from mass assignment, overwriting, or unauthorized backdating?
11. **Integration:** are event time and processing time used appropriately for reports, SLAs, caching, and auditing?
12. **Compatibility:** will changing timezone, field name, precision, nullability, or timestamp rules break old clients?

A **semantic breaking change** can occur even when the schema remains `type: string`—for example, changing `occurredAt` from “client-reported time” to “server receive time”. Therefore, version or plan transitions whenever field meaning changes.

## 20. References and Conclusion

- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): offset/UTC timestamp representation widely used in network communication.
- [ISO 8601 — Date and time representations](https://www.iso.org/iso-8601-date-and-time-format.html): standard family for date/time representations; RFC 3339 is a commonly used API profile.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP semantics, statuses, and metadata, including the `Date` header with distinct semantics from business timestamps.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): error format when request timestamps violate the contract.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): describing `format: date-time`, field read/write access, and schema constraints.
- [IANA Time Zone Database](https://www.iana.org/time-zones): authoritative source for regional time zone rules and related changes.
- [Martin Fowler — Bitemporal History](https://martinfowler.com/articles/bitemporal-history.html): distinguishing valid/effective time from system recorded time.

**Key takeaway:** **Client-supplied time** describes what the source *claims* happened; **server-recorded time** describes what the system *observed or persisted* at a defined boundary. Both are valuable yet non-interchangeable. Document the **origin, semantics, format, trust level, and usage rules** of every timestamp to handle offline work, retries, late arrivals, out-of-order events, and auditing reliably.
