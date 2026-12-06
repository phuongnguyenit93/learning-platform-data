# Criteria for Choosing Interaction Patterns by Environment, Latency, and Coupling

In an integrated system, not every exchange should use the exact same API call style. When a user opens an order-detail page, they expect fast feedback; when exporting a massive report, they can take a tracking ID and download the file later; when an order changes state, multiple other systems may need notification. Forcing a single interaction model onto every use case typically makes systems overly coupled or needlessly complex.

This lesson belongs to the **API Styles and Interaction Models** chapter in `INTEGRATION_API_FUNDAMENTALS`, treating APIs as communication contracts between systems. Its goal is knowing how to **select interaction patterns based on deployment environment, business-acceptable latency, and coupling between systems**, while weighing security, reliability, performance, and contract compatibility.

## 1. Separating Interaction Pattern from API Style and Technology

Before choosing, separate three distinct decisions:

| Decision | Question | Examples |
|---|---|---|
| **Interaction model** | Who initiates communication, does the caller wait for the outcome, and is data returned once or continuously? | Request–response, async job, event pub/sub, streaming |
| **Interface style** | Are exposed capabilities organized around resources, procedures, or queries? | Resource-oriented REST, RPC, GraphQL |
| **Protocol and format** | How are messages transported and encoded? | HTTP, WebSocket, message broker, JSON, Protobuf |

REST is commonly associated with HTTP operations on resources, yet an HTTP API can also **accept an asynchronous job** and return `202 Accepted`. gRPC supports both unary RPC and streaming; GraphQL queries/mutations follow request–response while subscriptions can stream updates over various transports. **Technology names alone do not lock in the interaction pattern.**

A sales platform might simultaneously use HTTP GET to display stock, async jobs to export reports, a broker to emit order-confirmation events, and SSE to update an operations board. Consistency belongs in **the meaning and contract of each interaction**, not in forcing every channel onto the same protocol.

## 2. Common Options Overview

| Interaction Pattern | How It Works | Fits When | What to Watch |
|---|---|---|---|
| **Synchronous request–response** | Client sends request and waits for response within the call | Fast lookups, immediate decisions | Timeouts, availability coupling, cascading failures |
| **Async job** | Client submits request; server accepts and processes later; client tracks outcome | Long processing, report exports, bulk imports | States, cancellation, terminal errors, idempotency |
| **Polling** | Client actively queries on an interval | Non-urgent updates; client cannot receive callbacks | Wasted requests, polling cadence, rate limits |
| **Webhook** | Server actively POSTs events to partner's registered URL | Notifying partners with reachable endpoints | Origin verification, retries, replay protection, duplicates |
| **Publish–subscribe** | Producer emits events to a broker; multiple consumers receive | Distributing changes to multiple services | Broker health, lag, ordering, schemas, delivery semantics |
| **Server streaming / SSE** | Server pushes multiple messages over a client-opened stream | Dashboards, continuous one-way updates | Disconnects, resume, proxy buffering, connection limits |
| **WebSocket / bidirectional** | Client and server exchange messages continuously | Chat, collaboration, interactive control | Sessions, auth, heartbeats, resync |
| **Batch / file exchange** | Exchanging records in scheduled batches | Reconciliation, large datasets, legacy systems | Cutoffs, schemas, reconciliation, batch latency |

Two frequently confused terms:

- **Synchronous** describes the caller waiting for a response. Internally, the server may still run asynchronous non-blocking code.
- **Asynchronous** does not mean "returns no response." The server can respond immediately confirming the task **was accepted**, while the business result arrives later.

Patterns also combine cleanly: HTTP starts a job, polling tracks status, webhooks signal completion; or GET loads initial state while SSE streams deltas.

## 3. Axis 1: Deployment Environment and Network Characteristics

Architecture starts from the physical constraints of both communicating parties.

| Environment | Common Constraints | Practical Direction |
|---|---|---|
| **Web browser** | CORS, tab lifecycle, proxy connection caps, standard tooling | Standard HTTP; SSE for one-way push, WebSocket for two-way when needed |
| **Mobile app** | Flaky networks, Wi‑Fi/4G handoffs, background execution limits, battery | Short requests, bounded retries, resync upon reconnect |
| **Internal microservices** | Shared SDK/infra control, yet still prone to timeouts and distributed failures | HTTP/gRPC for short queries; brokers/queues for background work or events |
| **External B2B partners** | Firewalls/NAT, auth policies, limited operating windows | HTTP APIs, webhooks when inbound is reachable, or batch |
| **Edge/IoT devices** | Low bandwidth, long offline spells, limited memory | Local buffering, batch uploads, device-friendly publishers |
| **Legacy systems** | Support only file/SFTP drops or fixed schedules | Batch transfers with explicit column, format, reconciliation, and error contracts |

**Inbound connectivity** frequently decides the design. If a partner sits behind a strict firewall and cannot expose a receiving endpoint, direct webhooks are unworkable without suitable intermediary infrastructure. The partner can poll status or fetch scheduled files instead.

**Long-lived connections** must also be tested against reality: proxies or load balancers drop idle connections; mobile OSes suspend background apps; consumers must reconnect cleanly and catch up on missed state.

Ask before selecting:

1. Who is allowed to initiate connections to whom? Are NAT, firewalls, or CORS involved?
2. Can clients keep connections open for minutes or hours?
3. Does the network impose bandwidth, cost, latency, or offline constraints?
4. Does infrastructure support brokers, gRPC, SSE/WebSockets, and monitoring for them?
5. Who operates and upgrades SDKs, gateways, certificates, and messaging systems?

There is no rule stating "internal networks require gRPC" or "mobile requires WebSockets." Business needs and operational capability drive the choice.

## 4. Axis 2: Which Type of Latency Does the Business Care About?

Saying "fast" hides three distinct metrics:

1. **Response latency:** from when a client sends a request until the initial response arrives, usually tracked at p50/p95/p99.
2. **Completion latency:** from when a request is accepted until the business task truly finishes.
3. **Propagation latency / freshness:** from when source data changes until consumers observe the update.

For example, a report-export endpoint returning `202 Accepted` in 100 ms achieves **low response latency**, yet the report may not finish for 5 minutes. If a service emits events instantly while a consumer has a 20,000-message backlog, **propagation latency** remains high.

### Synchronous Request Budgets

A request crosses multiple stages:

```text
Client → Network → Gateway/Auth → Service → Dependencies → Response
```

End-to-end latency accumulates across every stage, sequential calls, serialization, and queuing. When a service waits on many dependencies, the chain's tail latency can blow past budgets even when each dependency looks fast on average.

Never pick an arbitrary cutoff like "anything over 2 seconds must be async." Establish realistic SLOs from user journeys and network realities, measuring p95/p99 rather than averages alone.

| Need | Key Metric | Pattern to Evaluate |
|---|---|---|
| User opens product pricing page | Page response latency | Synchronous GET with appropriate caching |
| Confirm order submission | Time until server confirms receipt; consistency rules | Synchronous for mandatory checks; defer secondary work |
| Export quarterly report | Completion time until file is ready | Async job with status resource |
| Track delivery vehicle | Location/status freshness | Polling, SSE, or streaming |
| End-of-day reconciliation | Completion before cutoff deadline | Batch with reconciliation |

**Timeout never proves the server did not process.** An order `POST` can time out after the server committed yet before the response arrived. Retrying without idempotency creates duplicates; define idempotency keys or request-ID lookup.

## 5. Axis 3: Degree of Coupling

"Loose coupling" must be analyzed concretely, since no technology removes every form of dependency.

| Coupling Dimension | Question | Direct Synchronous Call | Event / Pub-Sub |
|---|---|---|---|
| **Temporal** | Must both sides be online simultaneously? | Generally yes, during the call | Consumer can process later if broker retains messages |
| **Location / Address** | Must producer know each consumer's endpoint? | Client must target the destination | Producer typically knows only topic/broker |
| **Data contract** | Which schemas and meanings bind both sides? | Request/response schema | Event schema, event types, versions |
| **Business semantics** | Must one side complete so an invariant holds? | Easy to enforce immediate decisions | Still exists; requires explicit pending/intermediate states |
| **Operational** | Which infrastructure components become shared dependencies? | Gateways, target service, DNS, network | Broker, publishers, consumers, schema registry |

For example, an order service rarely needs to wait for a **confirmation email** to finish sending. Emitting `OrderConfirmed` so the email service runs later makes complete sense. Conversely, if **authorizing payment** is mandatory before confirming an order, switching everything to events without defining pending states could falsely mark unpaid orders confirmed.

A broker reduces some coupling while introducing dependencies on **storage durability, retention, replayability, consumer lag, schemas, and broker operations**. Never describe event architectures as "zero coupling."

### When Is Synchronous Coupling Acceptable?

When a business decision requires an immediate answer and the provider is fast and reliable enough, calling directly makes sense. When that dependency goes down, specify the fallback behavior: reject the action, enter a pending state, or use bounded stale data where safe.

**Principle:** decouple in time for work that can finish later; preserve essential business invariants regardless of transport.

## 6. Pragmatic Selection Matrix

| Confirmed Condition | Starting Choice | Required Safeguards |
|---|---|---|
| Need immediate result within call budget | HTTP/gRPC unary request–response | Timeouts, authorization, bounded retries |
| Long processing; caller does not need to wait for final output | Async job | Terminal states, idempotency, result retention |
| One change triggers independent processing across multiple systems | Broker pub/sub | Durable emission, event schemas, dedup, lag monitoring |
| Partner wants notifications and has an HTTPS endpoint | Webhook | Signatures, retries, replay prevention, reconciliation |
| Client needs infrequent updates | Polling | Poll intervals, caching, rate limits |
| Browser needs continuous one-way updates | SSE | Proxy compatibility, reconnects, history recovery |
| Client and server need continuous two-way exchange | WebSocket / bidirectional streaming | Sessions, backpressure, heartbeats |
| Source/target is offline or exchanges data on schedule | Batch or buffer/queue | Cutoffs, checksums, reconciliation, retries |

This is a **starting point**, not a winner-takes-all list. A solution can combine patterns: an import job created via HTTP, completion signaled by webhook, and internal records fanned out via events.

## 7. Complete Example: Report Export via Async Job

A partner requests a reconciliation export of millions of transactions taking several minutes. Instead of holding one HTTP connection open until done, the API accepts the request and exposes a tracking resource.

```http
POST /v1/exports HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: export-20261120-partner-a-01

{
  "from": "2026-11-01",
  "to": "2026-11-20",
  "format": "csv"
}
```

Response after validation and durable acceptance:

```http
HTTP/1.1 202 Accepted
Location: /v1/exports/exp_782
Content-Type: application/json

{
  "id": "exp_782",
  "status": "queued",
  "statusUrl": "/v1/exports/exp_782"
}
```

**`202 Accepted` does not guarantee the job will succeed.** The server must persist state durably per contract before confirming acceptance.

Client polls status:

```http
GET /v1/exports/exp_782 HTTP/1.1
Accept: application/json
```

While running:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "exp_782",
  "status": "running",
  "progressPercent": 60,
  "pollAfterSeconds": 10
}
```

When finished:

```json
{
  "id": "exp_782",
  "status": "completed",
  "downloadUrl": "/v1/exports/exp_782/file",
  "completedAt": "2026-11-20T10:25:00Z"
}
```

`pollAfterSeconds` here is an API-specific convention, not a standard HTTP field. It hints how long the client should wait before checking again.

### Job State Machine

```mermaid
stateDiagram-v2
  [*] --> queued: Request accepted
  queued --> running: Worker picks up job
  running --> completed: Export finished
  running --> failed: Processing error
  queued --> cancelled: Cancelled before start
  running --> cancelled: Cancellation accepted
  completed --> [*]
  failed --> [*]
  cancelled --> [*]
```

This is a reference diagram. A system might add `cancelling` or forbid cancelling running jobs. Before publishing, nail down:

- **Idempotency:** do identical key and payload return the same job; how long are keys retained; how are mismatched payloads handled?
- **Lifecycle:** exact meanings of `queued`, `running`, `completed`, `failed`, and `cancelled`?
- **Terminal errors:** codes and details letting clients separate bad input, quota limits, and source failures.
- **Permissions:** who can view, cancel, or download results; do download URLs expire?
- **Polling cadence:** rate limits and handling for missing/expired jobs.
- **Consistency:** is the export a point-in-time snapshot or subject to concurrent mutations while running?

This pattern lowers response latency; **it does not shorten the underlying job**. Completion-time SLOs must be measured separately.

## 8. Example: Publishing Events to Multiple Consumers

An order is confirmed; reporting, email, and warehouse systems must react, yet can run afterward. To avoid making secondary work block order placement, emit an event:

```mermaid
flowchart LR
  ORDER["Order Service"] --> TX["Write order and outbox<br/>in same transaction"]
  TX --> PUB["Publisher"]
  PUB --> BROKER[("Broker / topic<br/>OrderConfirmed")]
  BROKER --> MAIL["Email consumer"]
  BROKER --> BI["Reporting consumer"]
  BROKER --> WMS["Warehouse consumer"]
```

Illustrative event contract:

```json
{
  "eventId": "evt_9321",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "orderId": "ord_2048",
  "occurredAt": "2026-11-20T09:15:00Z",
  "data": {
    "totalAmount": 250000,
    "currency": "VND"
  }
}
```

The event **describes what happened**, not a hidden command forcing every consumer to behave identically. Each consumer reacts according to its own responsibility.

A **transactional outbox** (when built on local transaction guarantees) prevents "order committed yet event lost because the process crashed before publishing." Still, publishers can deliver duplicates, so consumers need **idempotency/deduplication**.

Critical operational contract items:

1. **Delivery:** at-most-once, at-least-once, or a specifically scoped guarantee? Never assume global "exactly once" across systems.
2. **Ordering:** preserved per `orderId`/partition, or must consumers verify versions themselves?
3. **Schema:** required fields, handling newer versions and unrecognized events?
4. **Recovery:** retries, exponential backoff, dead-letter queues, and handling poison messages.
5. **Lag:** elapsed time from `occurredAt` until each consumer updates successfully.
6. **Security:** topic ACLs, retention periods, personal data minimization, and consumer authorization.

**Never emit `OrderConfirmed` before the business confirmation truly committed.** If payment is still pending, reflect that state accurately and keep events truthful to real business state.

## 9. Polling, Webhooks, SSE, and WebSockets: Same Update Need, Different Mechanics

| Criterion | Polling | Webhook | SSE | WebSocket |
|---|---|---|---|---|
| Who opens/initiates? | Client queries | Provider calls partner endpoint | Client opens HTTP stream | Client opens bidirectional socket |
| Data flow | Reply per request | Provider → consumer | Server → client on stream | Bidirectional |
| Best fit | Infrequent updates, job status | B2B partner notifications | Browsers needing one-way push | Real-time chat/collaboration |
| Primary risks | Empty requests, coarse cadence | Inbound URLs, signatures, retries, duplicates | Proxy buffering/drops, reconnects | Sessions, auth, backpressure, replay |

### Polling Is Simple at Low Frequency

A page updating every few tens of seconds can issue periodic GETs. Clients must stop once jobs reach terminal states, apply backoff/jitter under load, and obey rate limits. `ETag`/`If-None-Match` with `304 Not Modified` cuts bandwidth when nothing changes.

### Webhooks Work When Partners Accept Callbacks

Example provider delivery:

```http
POST /partner/webhooks/orders HTTP/1.1
Content-Type: application/json
X-Event-Id: evt_9321
X-Webhook-Signature: [signature per contract]

{
  "eventType": "OrderConfirmed",
  "orderId": "ord_2048"
}
```

`X-Webhook-Signature` here is an **illustrative header name**, not a universal standard. The contract must detail exact byte signing/verification, timestamps/replay defense, key rotation, retries, body limits, and unreachable-endpoint policies.

Receivers should return 2xx **only after durably persisting the event** per design; returning 2xx first and crashing before saving causes providers to stop retrying and lose events. Receivers must tolerate duplicates/reordering and maintain reconciliation paths for missed deliveries.

### SSE for One-Way Server Streams

Client opens connection:

```http
GET /v1/orders/ord_2048/stream HTTP/1.1
Accept: text/event-stream
```

Server streams SSE body with `Content-Type: text/event-stream`:

```text
id: evt_9321
event: status
data: {"orderId":"ord_2048","status":"confirmed"}

id: evt_9340
event: status
data: {"orderId":"ord_2048","status":"shipped"}

```

On reconnect, clients can send `Last-Event-ID` where supported. **SSE does not automatically provide durable replay**: to recover missed events, the server must retain history and implement resumption. Check proxy buffering, heartbeats, and idle connection timeouts.

### WebSockets When Bidirectional Exchange Is Truly Needed

WebSockets fit chat, collaborative editing, or devices streaming telemetry while receiving control commands. Applications must still define message schemas, send/receive permissions, sequences/versions, flow control, heartbeats, session lifetimes, and offline-resync rules. Keeping a socket open never guarantees messages arrive while a client loses connectivity.

## 10. Evaluating gRPC Unary and Streaming by Environment

An internal environment controlling servers, clients, and proxies can adopt gRPC for strongly typed Protobuf APIs. Example:

```protobuf
syntax = "proto3";
package inventory.v1;

service InventoryService {
  rpc GetAvailability(AvailabilityRequest)
      returns (AvailabilityResponse);
  rpc WatchAvailability(WatchRequest)
      returns (stream AvailabilityUpdate);
}

message AvailabilityRequest {
  string sku = 1;
  string location_id = 2;
}
message AvailabilityResponse {
  string sku = 1;
  uint64 available_quantity = 2;
}
message WatchRequest {
  repeated string sku = 1;
}
message AvailabilityUpdate {
  string sku = 1;
  uint64 available_quantity = 2;
}
```

`GetAvailability` illustrates unary RPC; `WatchAvailability` illustrates server-streaming. This is **not yet a production-complete contract**: add units, timestamps, location details, authorization, errors, reconnect behavior, and replay policies.

gRPC also supports client-streaming and bidirectional streaming. Verify SDK, gateway, load balancer, and target environment support. Browsers have limits with native gRPC; solutions like gRPC-Web carry version- and stack-specific streaming capabilities and constraints.

REST, GraphQL, and gRPC do not form a fixed speed ranking. Select based on contract fit, operability, tooling, and measurements on real payloads and loads.

## 11. Reliability: Retries, Duplicates, and Ordering

Every pattern requires an error contract. Differences lie in **where failures surface and how detection/recovery works**.

| Failure | Synchronous Call | Queue / Event / Async Job |
|---|---|---|
| Lost response | Client does not know if server processed | Client does not know if job creation or publish persisted |
| Dependency down | Direct error or timeout returned | Worker fails after task was accepted |
| Consumer offline | Unreachable until recovered | Can catch up later if broker retains long enough |
| Retry | Risks duplicate side effects | May redeliver the same message repeatedly |
| Ordering | Parallel calls can still race | Needs versions/sequences and explicit ordering guarantees |
| Traffic spike | Can saturate request path | Can build high backlog and lengthen completion latency |

**At-most-once** prioritizes avoiding duplicates at the risk of drops; **at-least-once** can redeliver, requiring idempotent consumers. Some platforms offer scoped **exactly-once** within a broker/transaction boundary, though never assume business effects spanning multiple systems automatically run once.

For example, a consumer creating a shipment upon receiving `PaymentCaptured` should record the processed `eventId` or enforce a unique business key **within the same state-changing transaction**, preventing two shipments if the event redelivers.

Distinguish milestones:

- **Received:** endpoint received full message bytes over the network.
- **Accepted:** request passed initial checks and persisted durably.
- **Processing:** work is underway.
- **Succeeded/Failed:** final business outcome is known.

Returning `200 OK` for a queued operation without clarifying state misleads consumers. For long tasks, `202 Accepted` with a status resource communicates much more accurately.

## 12. Security Tailored to Each Mechanism

- **Synchronous HTTP:** TLS, identity verification, per-resource authorization, input validation, rate limits, size caps, and cache policies for sensitive responses.
- **Webhook:** message signing/source verification, replay defense, URL validation to mitigate SSRF, bounded retries, and consumer permission checks.
- **Broker:** per-topic publish/subscribe ACLs, schema protection, encryption at rest and in transit, appropriate retention, and minimizing unneeded PII.
- **Stream/WebSocket:** connection-time auth, per-subscription permissions, caps on connection counts/message rates, and closing/updating access when policies revoke permissions.
- **Batch:** secure transfer channels, file-access authorization, checksums for corruption detection, signatures/auth against tampering, and retention limits.

A broker with long retention holds copies of data longer than a direct API call. Design data-protection and deletion policies accordingly. Picking a "fast" channel that skips authorization boundaries creates far more risk than the milliseconds saved.

## 13. Observability by Interaction Pattern

| Pattern | Metrics to Track | Warning Signs |
|---|---|---|
| Synchronous | Request rate, p95/p99 latency, error/timeout rates, dependency health | Rising tail latency, cascading timeouts |
| Async job | Queue wait, processing time, completion time, failed/cancelled counts, backlog | HTTP accepts jobs fast, yet completions fall far behind |
| Event pub/sub | Publish failures, consumer lag, redeliveries, DLQ depth, oldest event age | Broker ingests normally, yet consumers fall behind |
| Webhook | Delivery lag, retry counts, undelivered events, callback errors | Partners miss notifications for extended periods |
| Stream/WebSocket | Active connections, disconnect/reconnect rates, buffer size, dropped messages | Flaky connections, growing buffer memory |
| Batch | Processing duration, cutoff misses, record mismatches, file failures | Batches run on schedule yet drop or corrupt records |

Use request IDs, correlation IDs, and event IDs to trace flows across components. For async jobs, persist links from creation request to worker execution and output; never expect a single HTTP trace span to stay open until background work finishes.

SLOs and limits must name **the exact time metric**: p95 response latency for GET; p95 completion time for jobs; event delivery lag; webhook retry duration; max stream staleness.

## 14. Process for Selecting an Interaction Pattern

```mermaid
flowchart TD
  A["Business & consumer needs"] --> B{"Need final outcome<br/>in current call?"}
  B -->|Yes| C{"Fits within<br/>latency budget?"}
  C -->|Yes| D["Request–response<br/>with timeouts"]
  C -->|No| E["Review UX or<br/>intermediate states"]
  E --> F["Async job<br/>with status"]
  B -->|No| G{"Private task<br/>or notify many parties?"}
  G -->|Private task| F
  G -->|Many parties| H["Event pub/sub"]
  D --> I["Verify network, coupling,<br/>security, and SLOs"]
  F --> I
  H --> I
  I --> J{"Does client need<br/>continuous updates?"}
  J -->|No| K["Finalize contract"]
  J -->|One-way| L["Evaluate SSE / polling"]
  J -->|Two-way| M["Evaluate WebSocket / streaming"]
  L --> K
  M --> K
```

Apply step by step:

1. **Clarify what consumers need:** acknowledgment, completed business result, or change notification.
2. **Set time budgets:** response, completion, and freshness targets as testable metrics.
3. **Verify environment:** inbound callbacks, flaky networks, proxies, stream/broker support, and operations.
4. **Analyze coupling:** which systems must be online together, who owns final state, and which schemas/sources bind them.
5. **Choose the simplest sufficient option:** sync when within budget, async job for long work, pub/sub for fan-out, streaming when update frequency justifies it.
6. **Specify error and recovery contracts:** timeouts, duplicates, ordering, replay, idempotency, permissions, versioning, and monitoring.
7. **Test under real failures:** network drops, worker restarts, slow brokers, client reconnects, peak loads, and schema edits.

This diagram is a review aid, not a substitute for measuring and aligning with consumers.

## 15. Common Design Mistakes

| Mistake | Problem | Adjustment |
|---|---|---|
| Waiting on every task inside one request | Long jobs time out and lose progress visibility | Split out async jobs with explicit status |
| Assuming events mean zero dependencies | Brokers, schemas, and delivery remain dependencies | List each coupling type and required guarantees |
| Treating `202` as guaranteed success | Work can still fail after acceptance | Expose terminal states and error policies |
| Returning 2xx on webhooks before durable storage | Providers stop retrying when receiver crashes and drops data | Define ack point and durable storage/dedup |
| Holding WebSockets open for updates every few minutes | Wastes connections and adds reconnect complexity | Consider polling |
| Thinking a queue eliminates need for retries | Workers still fail and poison messages occur | Add backoff, DLQs, idempotency, and backlog alerts |
| Treating `Exactly once` as a system-wide guarantee | Effects across systems have separate transaction scopes | Define transaction boundaries and deduplication |
| Treating timeouts as "nothing happened" | Server may have committed before response dropped | Use idempotency keys and status lookups |

## 16. Practice Exercises

Select a starting interaction pattern and justify it using **environment, latency, coupling, and failure recovery**.

1. A mobile app must check permission to view an order before displaying it; the interactive flow needs an immediate answer.
2. An API accepts requests to convert 50 GB datasets taking tens of minutes; users download the file once complete.
3. Once an order is paid, email, BI, and CRM must react. Consumers may go offline temporarily.
4. An admin page only needs shipping status a few times per minute; sub-second updates are not required.
5. A B2B partner with an HTTPS endpoint wants notification when a report finishes.
6. A collaborative app exchanges continuous two-way edits and must recover cleanly after network drops.

### Suggested Answers

1. **Synchronous request–response** with auth/authorization, timeouts, and clear load-error states. Flaky connectivity must not be misread as "order does not exist."
2. **Async job** returning `202` with status resource, idempotency, retention/download access rules, and `failed/completed` terminal states.
3. **Pub/sub events** fit fan-out and temporal decoupling; require an outbox or durable emission, deduplication, retention, schemas, and consumer lag tracking.
4. **Polling** at an appropriate cadence is simpler than long-lived streams; evaluate SSE only if client count or freshness demands make polling unsuitable.
5. **Webhooks** with auth/signatures, retries, replay protection, deduplication, and reconciliation when partners miss callbacks.
6. **WebSockets or bidirectional streaming** with sequences/versions, resume/snapshots, session auth, backpressure, and conflict handling. An open socket does not keep state synced automatically across offline gaps.

### Contract Finalization Checklist

- [ ] Distinguishes receipt acknowledgment from final business outcome.
- [ ] Sets SLOs for response, completion, and freshness latency where appropriate.
- [ ] Verified client environments, inbound firewalls, proxies, and connection longevity.
- [ ] Analyzed temporal, address, schema, semantic, and operational coupling.
- [ ] Defined timeouts, retries, idempotency, duplicates, and ordering.
- [ ] Provides final-status lookup, recovery, and reconciliation after lost data.
- [ ] Enforces security appropriate to requests, webhooks, brokers, streams, or batches.
- [ ] Includes schema/versioning contracts and real operational metrics.
- [ ] Tested network drops, restarts, and overload across consumer journeys.

Choosing an interaction style comes down to answering three questions: **what does the consumer need to know and when; which systems must be available at the same time; and how much latency and dependency can the business tolerate**. From there, select synchronous calls, async jobs, events, streams, or batches backed by contracts clear enough to run reliably and evolve as integration needs grow.
