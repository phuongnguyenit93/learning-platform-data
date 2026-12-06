# Polling, Webhooks, and Streaming from an Integration Needs Perspective

When system A calls an API on system B, B cannot always return **the final outcome within the same request**. A report export might take several minutes; a shipment might change status hours later; an operations dashboard might need updates every second. Choosing how to communicate depends on **when information becomes available, which party initiates checks, whether the network allows inbound connections, and how much latency the receiver can tolerate**.

Three common models are:

- **Polling:** the consumer periodically calls an API to check status or fetch new changes.
- **Webhook:** the provider sends an HTTP request to a callback URL registered by the consumer when a matching event occurs.
- **Streaming:** both sides maintain an open connection to transmit multiple messages over time; depending on the protocol, the stream may be unidirectional or bidirectional.

Each model is a way of structuring **interaction within an API contract**, rather than three different "types of data." The same resource and the same business event can often be accessed through all three. A sound choice balances **latency, reliability, system load, security, deployment environment, and operability**.

## 1. Identify Needs Before Selecting a Mechanism

Consider an integration platform across sales, inventory, and shipping. Here are distinct scenarios:

| Business Need | Timing Profile | Usually Appropriate Model |
| --- | --- | --- |
| Accounting wants to know if a report export job has finished | Waits seconds to minutes; per-second updates unnecessary | Poll job status; optionally supplement with a webhook |
| Shipping carrier must report when a parcel is delivered | Irregular events; two organizations connected over the Internet | Webhook if the receiver can operate a public HTTPS endpoint |
| Dispatch dashboard needs continuous delivery progress | Frequent updates valuable over short intervals | Streaming if infrastructure and clients support it |
| Internal tool only needs to sync orders every 15 minutes | Multi-minute delay is acceptable; operational cost must be low | Cursor- or timestamp-based polling |
| Mobile app loses connectivity occasionally | Long-lived connections are unstable | Resync via read APIs; push notifications can serve as supplemental signals |
| Caller needs an instant result from a fast calculation | Can respond within request duration | Regular HTTP request–response; none of the three mechanisms is needed yet |

Do not adopt streaming merely because you want a "real-time" API, nor use webhooks for every asynchronous interaction. First quantify the constraints:

1. **Required data freshness:** is 30 seconds, 5 minutes, or sub-second delay acceptable?
2. **Change frequency:** do events happen a few times per day or hundreds of times per second?
3. **Scale:** how many clients, tracked entities, and concurrent connections exist?
4. **Inbound reachability:** does the consumer have a public HTTPS URL or can it only make outbound calls?
5. **Event criticality:** must no event be missed, are duplicates acceptable, and is ordering required?
6. **Operational environment:** gateways, proxies, NAT, firewalls, connection limits, timeouts, and monitoring budget.
7. **Recovery capability:** if a client is offline for two hours, can it catch up on current state and missed changes?

### Distinguishing State and Events

**State** answers: "Where does this object stand right now?" For example, `GET /v1/shipments/shp_18` returns `status: delivered`.

**Event** answers: "What happened?" For example, `shipment.delivered` carries `eventId`, `occurredAt`, and `shipmentId`. A single resource can emit many events over its lifetime; two distinct event histories can even arrive at the same current state.

~~~mermaid
flowchart LR
    A["Carrier<br/>Shipment"] -->|"updates state"| B["Current state source<br/>GET /shipments/{id}"]
    A -->|"emits events"| C["Event log<br/>shipment.in_transit, shipment.delivered"]
    C -->|"callback"| D["Webhook consumer"]
    C -->|"continuous stream"| E["Streaming consumer"]
    F["Polling consumer"] -->|"periodic GET"| B
    D -->|"GET to reconcile when needed"| B
    E -->|"GET to resync when needed"| B
~~~

This distinction matters: **receiving a notification does not mean you hold a complete, up-to-date, authoritative representation replacing all resource reads**. A webhook or stream usually tells you what changed; a read API serves as the reconciliation source of truth when needed.

## 2. Polling: Client Actively Checks on a Schedule

Polling is when the client calls an endpoint repeatedly at intervals or on a schedule defined by the contract. It does not require the server to call back into the client; thus it fits internal systems, outbound-only networks, and tasks with unknown completion times.

Suppose an accounting system requests a large reconciliation export:

~~~http
POST /v1/export-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "reportType": "reconciliation",
  "period": "2026-11"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/export-jobs/job_901

{
  "id": "job_901",
  "status": "queued",
  "links": {
    "self": "/v1/export-jobs/job_901"
  },
  "suggestedPollAfterSeconds": 10
}
~~~

`202 Accepted` only states that the server accepted the request for further processing; it **does not guarantee the job will complete**. `Location` specifies the tracking URI; `suggestedPollAfterSeconds` is an application field defined in this example, not a standard HTTP header/field. If an API uses the `Retry-After` header to suggest when to check next, document how clients should interpret it in that context.

The client polls the status endpoint at an appropriate interval:

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "job-901-v2"

{
  "id": "job_901",
  "status": "running",
  "progressPercent": 60,
  "resultUrl": null,
  "updatedAt": "2026-11-27T08:10:00Z"
}
~~~

When the job completes:

~~~json
{
  "id": "job_901",
  "status": "completed",
  "progressPercent": 100,
  "resultUrl": "/v1/export-jobs/job_901/result",
  "updatedAt": "2026-11-27T08:12:00Z"
}
~~~

If it fails, the contract should provide a terminal `failed` status and a machine-readable job error code, such as `EXPORT_SOURCE_UNAVAILABLE`, instead of leaving the client waiting indefinitely. A job may also define `cancelled` and `expired` based on business rules; the meaning of every status must be published.

### Polling Flow and Terminal State Handling

~~~mermaid
sequenceDiagram
    participant C as Accounting client
    participant A as API
    participant W as Report worker
    C->>A: POST /export-jobs
    A-->>C: 202 + Location: /export-jobs/job_901
    A->>W: Enqueue job
    loop Until terminal status or wait deadline expires
        C->>A: GET /export-jobs/job_901
        A-->>C: queued / running
        Note over C: Wait per schedule; may increase interval
    end
    W-->>A: Completed / Failed
    C->>A: GET /export-jobs/job_901
    A-->>C: completed + resultUrl / failed + error
~~~

Basic client algorithm:

~~~text
deadline = now + 10 minutes
interval = 10 seconds

while now < deadline:
    response = GET /v1/export-jobs/job_901
    if response.status in ["completed", "failed", "cancelled"]:
        return response
    wait(interval + small_random_jitter)
    interval = min(interval * 1.5, 60 seconds)

return "Timed out locally; query the same job ID later"
~~~

This is **pseudocode**. When the wait deadline expires **on the client**, do not assume the server job failed or was cancelled. The client can still query again later using the saved `jobId`. If job cancellation is desired, expose an explicit cancellation operation per contract and handle cases where cancellation fails because the job already finished.

### Polling Frequency Directly Drives Cost and Latency

With `N` clients or active jobs being tracked, each polling once every `T` seconds, the approximate request rate is:

\[
\text{Requests per second} \approx \frac{N}{T}
\]

For example, **1,000 jobs** polled **every 5 seconds** generate roughly **200 requests/second**, or **720,000 requests/hour** if sustained for an hour. If completions are distributed fairly evenly over time and no other optimization is used, average detection delay from the polling schedule is roughly **half the polling interval**; typical worst-case delay is close to one full interval. This is only an approximation excluding network latency and processing time.

Shortening the polling interval therefore speeds up detection at the expense of higher API load, cost, and wasted no-change requests. Common techniques:

- **Adaptive polling:** poll more often when completion is imminent and back off for longer jobs; or follow server-suggested intervals.
- **Exponential backoff with jitter:** suitable for transient errors and rate limits; prevents all clients from retrying at the exact same instant.
- **HTTP conditional requests:** if the server supports ETags, send `If-None-Match` to receive `304 Not Modified` when nothing changed; reduces bandwidth, though the server still handles the request.
- **Cursor/watermark polling:** for syncing change feeds, ask "what changed since cursor X?" instead of re-fetching every record.
- **Time and attempt bounds:** avoid infinite loops, especially during server outages.
- **Staggered schedules:** add jitter so jobs are not all polled on round-minute boundaries.

Conditional request example:

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
If-None-Match: "job-901-v2"
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "job-901-v2"
~~~

`304` carries no response body; the client continues using its stored representation according to caching rules. Be careful with sensitive information and per-user cache policies.

### Polling Change Feeds Differs from Polling Job Status

Keep two needs distinct:

- **Status of a single job:** `GET /export-jobs/{jobId}` returns one specific object.
- **Syncing changes:** `GET /orders/changes?cursor=...` or a clearly defined time filter. The API must define pagination, ordering, deleted records, and checkpoint resumption.

Using only `updatedSince=2026-11-27T...` without specifying timestamp precision, filter bounds, and pagination order can cause clients to miss records updated at the exact same timestamp. A server-issued cursor is usually more reliable for marking sync position. When a cursor expires, provide a way to fetch a fresh snapshot or recover per published rules.

### Long Polling: A Variant of Polling

With **long polling**, the client sends a request and the server may hold the connection for a bounded duration until a change occurs, then return the result. The client then sends the next request. This cuts down empty "no changes yet" responses and can lower latency compared to fixed-interval polling.

Long polling is still **a sequence of HTTP request–response calls**; it is not a long-lived streaming connection. It requires explicit timeouts across client, reverse proxy, and server, concurrency caps on waiting requests, and cursor continuation. If the server returns "no changes yet," clients should apply a sensible delay before re-calling to avoid resource-burning tight loops.

## 3. Webhook: The Event Producer Actively Sends Notifications

A webhook is an **event-driven HTTP callback**. When a business event happens, the provider invokes an endpoint registered by the consumer. It is well suited for cross-organization integrations with irregular events: order approved, refund completed, shipment delivered, partner account activated.

For example, a shipping system emits an event when parcel `shp_18` is delivered:

~~~mermaid
sequenceDiagram
    participant P as Shipping partner
    participant Q as Event delivery queue
    participant R as Consumer webhook endpoint
    participant D as Internal processing store
    P->>Q: Record shipment.delivered event
    Q->>R: POST /webhooks/shipments
    R->>R: Verify signature, check timestamp, check duplicates
    R->>D: Persist durably for downstream processing
    R-->>Q: 204 No Content
    D->>D: Update reconciliation, trigger business notifications
    Note over Q,R: Timeout or transient error => retry per policy
~~~

An HTTP callback might look like:

~~~http
POST /integrations/webhooks/shipping HTTP/1.1
Host: consumer.example.com
Content-Type: application/json
X-Webhook-Event-Id: evt_7b91
X-Webhook-Timestamp: 1795766400
X-Webhook-Signature: v1=<signature>

{
  "eventId": "evt_7b91",
  "eventType": "shipment.delivered",
  "occurredAt": "2026-11-27T08:00:00Z",
  "resource": {
    "type": "shipment",
    "id": "shp_18",
    "url": "/v1/shipments/shp_18"
  },
  "data": {
    "status": "delivered"
  }
}
~~~

**The header names and payload format above are illustrative conventions of this API**, not universal standards for all webhook systems. `<signature>` represents a signature placeholder, not an actual secret.

The receiver returns success once it has **validated and durably stored** the delivery:

~~~http
HTTP/1.1 204 No Content
~~~

Downstream business tasks can then proceed asynchronously. If the callback performs heavy work inline during the HTTP request, the sender may time out and retry, increasing duplicates.

### A Good Webhook Needs a Clear Subscription Lifecycle

Receiver and sender must agree on:

1. **Registration:** who may create subscriptions, what callback URL is used, which event types are subscribed, and which tenant scope applies.
2. **Endpoint verification:** how the sender verifies the subscriber actually controls the callback address (e.g., a verification challenge step).
3. **Channel security:** HTTPS, credentials/signatures, key rotation, and subscription revocation.
4. **Event format:** `eventId`, `eventType`, timestamp, target object ID, schema version, and accompanying data.
5. **Acknowledgment criteria:** which HTTP statuses count as accepted; what the timeout limit is.
6. **Retry policy:** when retries happen, max duration, backoff schedule, and where attempt counts can be inspected.
7. **Missed events:** how to view delivery history, trigger controlled replay, or reconcile against a read API.
8. **Schema evolution:** optional fields, event versioning, and support window for older formats.

Some providers let users configure webhooks in a console; others expose a subscription API. The contract should describe the actual mechanism offered rather than assuming clients can pass arbitrary callback URLs on every request.

### Signature Verification and Replay Prevention

Attackers can send forged HTTP POST requests to a public endpoint. Checking only `eventType` or recognizing a `shipmentId` is **not enough**. A common pattern uses **HMAC-SHA256** with a shared secret over the raw HTTP body:

~~~text
signed_content = timestamp + "." + raw_request_body
expected = HMAC_SHA256(shared_secret, UTF8(signed_content))
verify_signature_in_constant_time(expected, received_signature)
reject_if_timestamp_outside_allowed_window()
reject_if_event_id_already_processed_or_recorded()
~~~

This is illustrative pseudocode. The contract must specify the exact bytes signed, signature encoding, signature version, header names, clock-skew window, and which key is used; **never reorder keys or parse and re-serialize JSON before verifying HMAC**, as differing bytes break verification. Store webhook secrets in a secret manager, never in URLs, source code, or logs.

Distinguish two layers of defense:

- **Timestamp/nonce and signature:** detect forged messages and limit replay within a time window.
- **Event ID and recorded processing result:** prevent business logic from executing twice when the sender legitimately retries a valid event.

The sender must also guard against **SSRF** when users configure callback URLs: validate destinations, block internal IPs/metadata endpoints per policy, and control redirects and DNS resolution appropriately. The receiver should cap request sizes, validate content types, and avoid trusting payload fields blindly for authorization decisions.

### Delivery Does Not Mean Exactly-Once Processing

In distributed networks, it is common for a sender to deliver a webhook and the receiver to process it successfully while the HTTP response gets lost. Because the sender does not know it succeeded, it retries. Thus most webhook systems provide **at-least-once delivery**: an event may arrive **multiple times**.

To handle this safely:

- Attach a stable `eventId` across retries of **the same event**.
- On receipt, check and record `eventId` in durable storage with a uniqueness constraint.
- Apply business updates so duplicate delivery causes no duplicate effect; ideally record event receipt and apply business state in the same transaction, or use a clear recovery strategy.
- Return a 2xx code only after **durable acceptance**; on transient errors, return an appropriate status so the sender retries per contract.
- Monitor retries, dead-lettered events, and periodic reconciliation, since events can still be missed if retention expires or a subscription is disabled.

Also never assume webhooks arrive in the order they occurred. `shipment.delivered` may arrive before `shipment.in_transit` due to retries or parallel delivery. When order matters, the contract should provide a scoped sequence number or resource version. The receiver should ignore stale updates, buffer out-of-order events, or fetch the **latest state** via `GET /shipments/{id}`. Never infer canonical order from client arrival time.

### When Are Webhooks Hard to Apply?

Webhooks require the receiver to expose an endpoint **reachable by the sender** and operate it with HTTPS, security, logging, monitoring, and retry handling. They are unsuitable if the consuming app can only make outbound calls and runs no callback server, or if a partner's network blocks inbound traffic. Registering an intermittently online endpoint (like a user's laptop) also risks missed notices if the provider does not buffer long enough.

In those scenarios, polling or a client-initiated streaming connection is usually easier to operate. Even when using webhooks, provide a **query/reconciliation API** to fill gaps when callbacks fail to arrive.

## 4. Streaming: Keeping a Data Stream Open for Continuous Updates

Streaming lets a consumer receive multiple messages over an open connection. It fits when data changes rapidly and low latency provides real value: operational dispatch boards, real-time progress, market prices, or telemetry from thousands of devices.

**Streaming is an exchange pattern**, not the name of a single protocol. Common options:

| Technology | Data Direction | Strengths | Constraints to Check |
| --- | --- | --- | --- |
| Server-Sent Events (SSE) | Server → client | Simple for one-way server updates over HTTP; `text/event-stream` format | Long-lived connections, proxy buffering/timeouts, reconnects, browser connection limits |
| WebSocket | Client ↔ server | Bidirectional exchange on a persistent connection; fits collaboration and interactive control | Connection management, heartbeats, framing, auth, reconnects, backpressure |
| gRPC streaming | Client-streaming, server-streaming, or bidirectional depending on method | Typed schemas with Protocol Buffers; convenient for service-to-service | HTTP/2 infrastructure, proxy/load balancer support, client support, deadlines, flow control |
| HTTP response streaming | Server → client in a single response | Can suit streaming sequences or incrementally generated results | Chunk framing, timeouts, mid-stream errors after headers are sent, resume support |

A streaming API is not inherently better than webhooks: if an event happens only a few times a day, holding thousands of idle connections open may be uneconomical. Conversely, polling every 200 ms from thousands of clients is usually inefficient compared to pushing updates over a stream.

### SSE Example for Progress Tracking

The client subscribes to the progress stream:

~~~http
GET /v1/export-jobs/job_901/events HTTP/1.1
Accept: text/event-stream
Authorization: Bearer <access-token>
~~~

The server keeps an open response and emits events over time:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

id: job_901:17
event: job.progress
data: {"jobId":"job_901","status":"running","progressPercent":60}

id: job_901:18
event: job.completed
data: {"jobId":"job_901","status":"completed","resultUrl":"/v1/export-jobs/job_901/result"}

~~~

Each SSE event ends with **a blank line**. `id` identifies the stream position when the server supports resume; `event` specifies the event type; `data` holds the application payload, JSON-encoded here. Under SSE rules, the server can send comment lines starting with `:` as heartbeats to keep connections alive through proxies.

SSE clients support automatic reconnection; browsers can send `Last-Event-ID` to resume after the last received event. **Whether the server actually retains history and replays missed events remains an API contract responsibility.** If history has expired, the server needs a way to signal a gap and instruct the client to fetch a snapshot and resume from a new checkpoint.

A practical note: the native browser `EventSource` API does not let you set arbitrary request headers like `Authorization`. When a bearer token header is required, use an HTTP client capable of reading streams or design same-origin/cookie auth per policy. Avoid placing long-lived access tokens in query strings.

### WebSocket When Bidirectional Interaction Is Needed

For a dispatch console, the client both receives progress updates and sends quick control commands; WebSocket may fit well:

~~~text
Client -> Server:
{"type":"subscribe","resource":"shipment","id":"shp_18"}

Server -> Client:
{"type":"shipment.updated","eventId":"evt_56","shipmentId":"shp_18","status":"in_transit"}

Client -> Server:
{"type":"unsubscribe","resource":"shipment","id":"shp_18"}
~~~

This is an **illustrative application protocol** on top of WebSocket. WebSocket only provides frame transport; conventions such as `type`, message schemas, connection authentication, per-command authorization, ordering, acknowledgments, retries, and catch-up **must be designed explicitly**. Never equate "having a WebSocket connection" with guaranteed delivery or no duplicates.

In integration systems, also address:

- **Heartbeats/ping-pong** and dead-connection detection times.
- **Reconnection with jitter** when gateways or servers redeploy.
- **Connection limits** and memory/CPU budgets for long-lived connections.
- **Backpressure:** if a receiver processes slower than the emit rate, enforce buffer caps, throttling, stream termination, or coalescing/resync signals.
- **Ordering:** if required, specify whether order holds per resource, per partition, or globally; never assume ordering across multiple connections.
- **Resume:** provide sequences/cursors with defined retention, or instruct clients to load a snapshot when replay is unavailable.

### gRPC Streaming for Service-to-Service Integration

gRPC can fit well when two backend services control their deployment environment, want typed schemas, and exchange frequent traffic. Example server-streaming method in Protocol Buffers:

~~~proto
syntax = "proto3";

service ShipmentEvents {
  rpc Subscribe(SubscribeRequest) returns (stream ShipmentEvent);
}

message SubscribeRequest {
  string shipment_id = 1;
  string resume_cursor = 2;
}

message ShipmentEvent {
  string event_id = 1;
  string shipment_id = 2;
  string status = 3;
  string next_cursor = 4;
}
~~~

This is a simplified interface model. gRPC streaming typically runs over HTTP/2; **clients, proxies, load balancers, and gateways must support** the required mode. The contract still needs rules for authentication, deadlines, stream cancellation, flow control, restarts after interruption, and handling un-replayable history. Typed schemas alone do not solve reliability and synchronization problems.

## 5. Side-by-Side Comparison of the Three Models

| Criterion | Polling | Webhook | Streaming |
| --- | --- | --- | --- |
| Who initiates the interaction? | Client calls API | Provider calls consumer's callback | Usually client opens the stream; data flows per protocol |
| When does data arrive? | On the next scheduled check | When the event is sent and callback handles it | When messages are emitted over an active connection |
| Latency | Governed by schedule/poll interval | Typically low absent backlog/retries | Can be very low with healthy connections and capacity |
| Cost when changes are rare | Many requests yielding no changes | Sent only when events occur | Must maintain long-lived connections if kept open continuously |
| Cost when changes are frequent | Easy to miss intermediate states if only reading current snapshot | Can require many callbacks and retry queues | Efficient for frequent updates, but requires backpressure |
| Connectivity requirements | Client only needs outbound calls | Consumer needs a reachable callback endpoint | Client/infrastructure must support long connections and reconnects |
| Handling disconnection | Next poll catches up via state/cursor | Needs retries, event storage, and reconciliation | Needs reconnect, resume, or snapshot reload |
| Event ordering | Known only if changes API/cursor defines it | Not guaranteed in order by default | Depends on protocol, partitioning, and application contract |
| Primary security focus | Tokens, resource permissions, rate limits | Signatures, replay prevention, SSRF protection, subscription permissions | Connection auth, per-subscription/message auth, resource limits |
| Strongest fit | Long jobs, slowly changing data, outbound-only clients | Cross-organization business events | Dashboards, interactive control, high-frequency data |

**Do not confuse transport mechanism with delivery guarantees.** Polling can miss intermediate states when reading only snapshots; webhooks can duplicate or arrive late; streaming can drop gaps during reconnects. If business rules require **no missed changes**, add an event log, cursors/checkpoints, retention policies, and recovery procedures.

## 6. One Task Can Support Multiple Interaction Channels

Suppose a platform handles large data exports for partners. A cohesive combined contract could be:

~~~text
POST /v1/export-jobs
  -> 202 + Location: /v1/export-jobs/job_901

GET /v1/export-jobs/job_901
  -> Snapshot of queued/running/completed/failed status

POST https://partner.example.com/webhooks/exports
  -> Notification of export.completed / export.failed when events occur

GET /v1/export-jobs/job_901/events
  -> Progress SSE stream for monitoring apps with direct connections
~~~

All share the same `jobId` and business state, while each channel serves a distinct need:

- **POST + GET status:** always provides a read and reconciliation path, suited to clients that cannot accept callbacks.
- **Webhook:** wakes up partner systems upon completion without continuous polling.
- **SSE:** serves operators watching near-real-time percentage progress without requiring a webhook endpoint.

~~~mermaid
flowchart TD
    C["Partner creates export job"] -->|"POST /export-jobs"| A["API creates job, returns 202 + jobId"]
    A --> Q["Asynchronous processing"]
    C -->|"Scheduled GET status"| S["Current job snapshot"]
    Q --> S
    Q -->|"Completion/failure event"| E["Event dispatcher"]
    E -->|"HTTPS POST callback"| W["Partner system: webhook"]
    E -->|"Progress SSE"| U["Operations dashboard"]
    W -->|"GET reconciliation"| S
    U -->|"GET resync"| S
~~~

This design has **one source of truth for job state** and multiple change-notification channels. A webhook or SSE message can carry only `jobId` and event type, letting the receiver read full details via the API when needed. That is especially useful when payloads contain sensitive data or require field-level authorization.

### When Using Multiple Channels, Avoid Creating Two Divergent Truths

If a webhook announces `completed` while `GET /export-jobs/{id}` still returns `running` due to replica lag, establish clear rules: emit events only once readable data is ready, or document consistency lag and read-retry guidance. The contract should specify:

1. When events are emitted relative to state-changing transactions.
2. Version/sequence numbers used to detect stale messages.
3. Which read API is the source of truth and when changes become visible.
4. How to recover when webhooks or streams break.
5. How to deduplicate if a client receives both webhooks and stream updates for the same event.

In critical systems, **transactional outbox** is a common implementation pattern for persisting state changes and event intent consistently before distribution. That is a provider-side architectural choice; integrators care primarily about the observable guarantees stated in the contract rather than internal mechanics.

## 7. Guarantees to State Explicitly in the Contract

A complete integration API contract describes not only schemas, but also what happens when networks and systems behave imperfectly.

### 7.1. Delivery and Ordering Guarantees

- **At-most-once:** events can be lost, but the delivery mechanism does not intentionally resend a delivered message.
- **At-least-once:** events can arrive multiple times; receivers must handle duplicates safely.
- **Exactly-once business effect:** when needed, usually achieved via **stable event IDs, deduplication, transactions, and idempotent processing rules**; never assume it comes for free from webhooks, SSE, or WebSockets.

Clarify whether ordering is guaranteed **per resource**, per partition, or not guaranteed at all. For instance, `seq=12` on one shipment cannot be compared directly to `seq=12` on another shipment if sequences are only meaningful per shipment.

### 7.2. Connection Lifecycle and Outages

The contract should cover:

- Polling: recommended/max frequency, stop conditions, cursor expiration, and rate-limit errors.
- Webhook: callback timeouts, HTTP ack criteria, retry/backoff schedules, retention limits, replay mechanisms, and disabled-subscription notices.
- Streaming: handshakes, heartbeats, idle timeouts, reconnect behavior, connection caps, resume cursors, and slow-consumer handling.

Never instruct clients to retry indefinitely. Once retry counts or retention windows expire, provide reconciliation mechanisms and operational alerts.

### 7.3. Channel-Specific Security Considerations

| Aspect | Essentials |
| --- | --- |
| Polling | HTTPS, appropriate tokens, per-resource and per-tenant authorization, rate limits, sensitive-field filtering |
| Webhook | HTTPS callbacks, signature verification over raw body, replay protection, secret storage and rotation, URL registration validation |
| Streaming | Appropriate TLS/WSS/HTTP2, connection auth and subscription authorization, token lifetime handling, connection resource caps |
| All three | Never pass secrets in URIs/logs, versioned schemas, input validation, data-retention policies, and auditability |

For webhooks specifically, receiving an event from a "trusted" system does not mean its payload can directly trigger payouts or refunds without checking business preconditions, resource identity, current state, and duplicate protection.

### 7.4. Observability and Reconciliation

Track meaningful operational metrics for each mechanism:

- **Polling:** `304`/unchanged response ratio, request rate, endpoint latency, and rate-limited clients.
- **Webhook:** pending event queue, delivery success rate, emit-to-deliver latency, retry counts, and permanently failed deliveries.
- **Streaming:** active connection count, message rate, buffer utilization, reconnect counts, and resync counts.
- **Shared:** request/correlation IDs, state-change-to-client-observation lag, cross-system data drift, and recovery time.

Metrics and logs must enable incident investigation without leaking tokens, sensitive payloads, or signatures.

## 8. Choosing a Mechanism Under Practical Constraints

Use the following decision flow as a starting point:

~~~mermaid
flowchart TD
    A["Need data updates from another system"] --> B{"Need outcome immediately<br/>in a short request?"}
    B -->|"Yes"| C["Standard HTTP request-response"]
    B -->|"No"| D{"Need frequent continuous<br/>low-latency updates?"}
    D -->|"Yes"| E{"Clients/infra support<br/>long-lived connections?"}
    E -->|"Yes"| F["Streaming<br/>SSE / WebSocket / gRPC"]
    E -->|"No"| G["Polling / long polling<br/>and architectural review"]
    D -->|"No"| H{"Does receiver have an<br/>available HTTPS callback?"}
    H -->|"Yes"| I["Webhook for events<br/>+ read/reconciliation API"]
    H -->|"No"| J["Scheduled/cursor polling"]
~~~

This diagram is only a starting point. Business reliability rules, audit requirements, and infrastructure limits can alter the decision. For example, a high-frequency stream where zero missed updates are allowed may still need a snapshot endpoint and an event log alongside streaming.

### Case A: Long-Running Payment Task

The system submits a payment request whose outcome may arrive seconds later. Do not hold the initial request open indefinitely. Typically use a **payment/job resource with a stable ID**, return `202 Accepted` when appropriate, and support polling. Webhooks can supplement with `payment.completed`/`payment.failed` if the receiver operates a callback endpoint. To prevent double charges, pair a dedicated idempotency mechanism on **transaction creation** with reconciliation against authoritative payment status.

### Case B: Shipping Partner Updates Milestones Over Time

A parcel changes status irregularly. Webhooks fit well when the partner runs a receiving endpoint; the receiver deduplicates on `eventId`, checks state/sequence, and reconciles periodically via a read endpoint. Polling every few minutes can work if the receiver lacks a callback server and the latency is acceptable.

### Case C: Dashboard Displaying Thousands of Devices

Metrics update every second. Polling per device causes massive request volume; webhooks per reading generate excessive callbacks. Streaming via SSE (if the server only pushes to a display) or WebSocket/gRPC streaming (when bidirectional or service-to-service communication is needed) generally fits better. Enforce rate limits, sampling/coalescing, backpressure, and state reload on reconnect.

### Case D: Nightly Partner Data Sync

Multi-hour delay is acceptable and the source system does not support subscriptions. **Cursor-based polling or batch APIs** with durable checkpoints are far easier to operate than holding a stream open overnight. For large volumes, support pagination and resumability after errors to avoid reloading everything.

## 9. Common Misconceptions and Fixes

| Common Misconception | Why It Causes Trouble | Better Design Approach |
| --- | --- | --- |
| "Polling is simple, so just call every 1 second." | Many clients create huge load even when nothing changed | Choose intervals per SLA, with backoff/jitter and rate limits |
| "Webhooks arrive once, no need to store IDs." | HTTP responses can be lost and providers retry | Persist `eventId`, process idempotently, and honor retry rules |
| "Webhook events always arrive in order." | Retries, queues, and parallel workers reorder deliveries | Use sequences/versions and fetch latest state when needed |
| "`202` means the work succeeded." | `202` only acknowledges receipt for processing | Return a job ID, status, and tracking URI |
| "WebSocket guarantees zero lost messages." | Disconnects lose unreceived or unacknowledged gaps | Use resume cursors or snapshot reloads plus ack rules |
| "SSE automatically replays every event." | Servers might not retain history or cursors expire | Publish explicit replay and resync policies |
| "Snapshot polling suffices to audit every change." | Intermediate transitions can happen between polls | Use a cursor-based change feed or event log when history matters |
| "Signed webhooks mean every action in the payload is safe." | Signatures authenticate origin, not authorization or business validity | Check preconditions, deduplicate, and verify authoritative data |
| "Once you pick one model, you don't need a read API." | When events are missed, receivers cannot determine current state | Retain an appropriate read/reconciliation endpoint |
| "Streaming always uses fewer resources." | Long-lived connections consume state and operational overhead | Measure connection count, throughput, latency, and size for real load |

## 10. Pre-Publication Integration Contract Checklist

- [ ] Latency and change-frequency requirements are concrete; synchronous outcomes, asynchronous jobs, and event notices are distinguished.
- [ ] Stable resource IDs, status schemas, and terminal states are clearly defined.
- [ ] Polling: recommended intervals, rate limits, stop conditions, error handling, and cursor/checkpoint rules for change sync are specified.
- [ ] Webhook: registration, callback verification, signatures, replay protection, deduplication, timeouts, retries, and missed-event reconciliation are documented.
- [ ] Streaming: client-compatible protocol, heartbeats, reconnects, connection caps, backpressure, and resume/resync mechanisms are defined.
- [ ] HTTP codes, structured errors, and handling rules for `429`, `5xx`, and timeouts are published.
- [ ] Ordering, duplication, retention limits, and consistency between events and read APIs are described.
- [ ] Resource, tenant, subscription permissions, and sensitive-data protections have been verified.
- [ ] Monitoring metrics and procedures to detect/repair drift after outages are in place.
- [ ] Event schema versioning and backward compatibility with older clients are managed consistently.

## 11. Self-Practice: Picking a Model for Each Scenario

**Scenario 1.** A partner allows only outbound Internet connections and needs to know about roughly 30 completed orders per day. A 10-minute delay is acceptable. What should you choose?

**Hint:** Polling via a status-filtered API or change cursor. No public webhook endpoint is required; limits and checkpoints prevent re-fetching the entire dataset.

**Scenario 2.** An e-commerce gateway needs to react to payment success at a few events per minute. The system has a public HTTPS endpoint. Duplicate events would ship goods twice. What should you choose?

**Hint:** Webhooks with signature verification, `eventId` deduplication, durable persistence, and payment-status reconciliation via a read API. Enforce duplicate prevention before fulfilling orders. Keep fallback polling to recover after webhook downtime.

**Scenario 3.** An operations dashboard continuously displays vehicle locations from thousands of devices. Only server-to-client updates are needed, without frequent client control commands. What should you choose?

**Hint:** SSE can fit unidirectional tracking clients; verify proxy behavior, connection caps, and update rates. If bidirectional commands or typed backend-to-backend protocols are needed, consider WebSocket or gRPC streaming. Regardless of channel, implement throttling and resync on disconnect.

**Scenario 4.** A receiver gets webhook `order.completed` at 09:02 and then `order.processing` at 09:04 because an older event was retried. Should it roll the order status back from `completed` to `processing`?

**Hint:** Never automatically. Use per-order versions/sequences or fetch authoritative state from the read API. Event arrival time is not business state-transition order.

## Key Takeaways

**Polling** fits when the client initiates checks, networks only permit outbound connections, and periodic latency is acceptable. **Webhooks** fit event-driven notifications between systems with reachable endpoints, provided authentication, retries, and duplicates are handled. **Streaming** fits continuous low-latency updates when infrastructure supports long-lived connections, reconnects, and backpressure. All three require an explicit contract covering **resource identity, state vs. events, consistency, authorization, recovery, and compatibility** to form a reliable integration.
