# When Request–Response Fits and When Another Communication Pattern Is Needed

## 1. The Big Picture: Not Every Task Should Wait on One HTTP Response

Suppose a retail application has four features:

1. When opening a product page, the app needs to know the **current price and stock**.
2. When clicking "Place order", the customer needs to know **whether the order was created or rejected**.
3. When requesting a monthly report export, the job may run for **several minutes**.
4. When payment or delivery status changes, multiple systems need to be **notified** and the app may need continuous updates.

In the first two situations, **HTTP request–response** usually fits well: the client sends a request to the server and uses the response to decide the next step. Yet for a long-running report, keeping one request open until the file finishes exporting is unnecessary; and when multiple systems care about one event, forcing the event producer to call each side sequentially with synchronous HTTP requests is unnecessary.

**The crucial question is not "Can HTTP do it?" but "Which model accurately expresses the dependencies, timing, and reliability of the business process?"** HTTP can still be used to initiate background jobs, polling, webhooks, SSE, and certain streaming mechanisms. Meanwhile, message queues or publish–subscribe may use other protocols and infrastructure.

In the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module, the goal is to understand the HTTP journey through URL, method, headers, body, status, caching, redirects, protocol versions, and connections, and then know **when the ordinary Q&A journey suffices and when another pattern is needed**.

### Terms to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| **Request–response** | One request paired with the response belonging to that request | `GET /v1/products/P-42` → `200 OK` |
| **Business synchronous dependency** | The next step needs to know the previous step's result | Confirming cart only after server checks price |
| **Programmatic asynchronous API** | Thread/event loop does not need to block while waiting on I/O | Java `sendAsync()`, JavaScript `fetch()` |
| **Background business processing** | Server accepts work and finishes across one or more interactions | `POST /reports` → `202 Accepted` |
| **Event-driven notification** | When something happens, the emitter notifies one or more interested parties | `OrderPaid` to billing and shipping services |
| **Streaming** | Data arrives incrementally in a stream instead of waiting for all content before using | SSE, video, chunked responses |

> **HTTP does not require client code to be blocking.** A request–response call can execute using non-blocking futures/promises; that does not automatically turn the business process into a background job. Conversely, a blocking client can still receive `202` when the server has merely accepted a long task.

## 2. Before Picking Technology, Identify the Relationship Between Both Sides

Answer six questions:

1. **Does the client need the result immediately to continue?** Without the result, can the screen action not complete, or can it display "Processing"?
2. **How long does the operation take and how variable is it?** Tens of milliseconds, a few seconds, or many minutes? Is there a risk of exceeding browser/gateway timeouts?
3. **How many parties need the result?** One client asking one server, or multiple independent services needing the same event?
4. **Must the receiver be online at the exact same moment?** If the receiver is temporarily down, must the message be retained for later processing?
5. **What guarantees are needed?** Just a fast response, or durable persistence, deduplication, ordering, progress tracking, and recovery?
6. **Which direction does data flow?** Client asking server, server pushing updates, or both sides exchanging continuously?

Each question shapes design. For example, "very fast processing" **does not prove** request–response should be used: if an event needs broadcasting to dozens of independent services, publish–subscribe can still fit. Similarly, "long-running work" does not always require a broker: a `202` API combined with a job store and polling may suffice.

### Initial Selection Matrix

| Prominent need | Pattern to consider | What must be verified |
|---|---|---|
| Query info needed immediately, fast processing | HTTP request–response `GET` | Timeouts, caching, authorization, schema |
| Send short command and need immediate confirmation | HTTP request–response `POST/PUT/PATCH` | Idempotency, consistency, business errors |
| Processing takes many seconds/minutes, cannot hold request long | HTTP `202` + job ID + polling/callback | Job state persistence, expiration, failures |
| Send work for a worker that may be temporarily offline | Durable queue + worker | Persistence, ack, retries, dead-letter, deduplication |
| One event consumed by multiple systems | Publish–subscribe / event bus | Independent subscribers, schema versioning, ordering |
| Third party wants notification when outcome changes | Webhook | Signature verification, retries, duplicates, public endpoint |
| Browser needs near-real-time one-way updates | SSE or long polling | Long-lived connections, reconnects, proxies/caches |
| Both sides exchange frequently bidirectionally | WebSocket | Sessions, heartbeats, authorization, delivery |
| Continuous, high-volume data download | HTTP streaming | Backpressure, memory, mid-stream termination |

The matrix does not replace contract design. One product can **combine multiple mechanisms**: HTTP to create orders, queues for internal work, webhooks for payment results, and SSE to update the screen.

## 3. Quick Decision Tree

```mermaid
flowchart TD
    A["One component needs to interact with another"] --> B{"Need result immediately to continue?"}
    B -- "Yes" --> C{"Processing time fits HTTP deadline?"}
    C -- "Yes" --> D["HTTP request–response"]
    C -- "No" --> E["202 + job resource + result tracking"]
    B -- "No" --> F{"Need durable delivery while receiver offline?"}
    F -- "Yes" --> G["Durable queue / worker"]
    F -- "No" --> H{"One event consumed by multiple parties?"}
    H -- "Yes" --> I["Publish–subscribe / event bus"]
    H -- "No" --> J{"Need real-time updates pushed to client?"}
    J -- "One-way" --> K["SSE / long polling / webhook depending on client type"]
    J -- "Two-way" --> L["WebSocket"]
    J -- "No" --> M["HTTP request–response or simple internal processing"]
```

The tree is meant to **guide follow-up questions**, not serve as a rigid algorithm. For instance, background work can be triggered by HTTP and placed onto a queue; queue results are then pushed out over SSE. Conversely, a small system can run reliably on HTTP + database without needing a broker yet.

## 4. When Request–Response Is the Right Fit

Request–response is particularly effective when:

- There is **one active requester** and one clearly responsible responder.
- The operation can finish within a **reasonable wait deadline**, fast enough for the user or calling service to use the result.
- The client needs status and representation **within the same interaction turn**.
- The URL, method, headers, body, schema, and status code contract is easy to describe, test, and log.
- The receiver can be called directly and the system accepts **availability coupling at call time**.

Product read example:

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "p42-v4"

{"id":"P-42","price":120000,"currency":"VND","available":3}
```

In this call, the client needs data to render the page. `200 OK` is the **HTTP result**; `Content-Type` guides body reading; `Cache-Control` and `ETag` help decide whether to reuse or revalidate the representation.

A request to an `https` URL may traverse DNS, connection/TLS, proxy, or gateway before reaching the server. **Not every request needs a new connection**: HTTP/1.1 can reuse TCP, HTTP/2 multiplexes multiple streams over TCP, and HTTP/3 uses QUIC/TLS 1.3 over UDP. Transport differences do not alter `GET`'s data-reading intent.

### Request–Response Does Not Mean Results Always Succeed

A product-read API can return `404 Not Found` if the ID does not exist, `401 Unauthorized` when authentication is required, `403 Forbidden` when disallowed, `429 Too Many Requests` when rate limits are exceeded, or `503 Service Unavailable` when temporarily unavailable. Those are still **valid HTTP responses at the protocol level**, and the client should handle them according to status and error schema.

DNS, TLS handshake, or connection drop errors can happen **before an HTTP response exists**; in that case the client only gets an exception/transport error, with no HTTP code to read.

## 5. When a Write Operation Needs a Confirmation Answer

For example, a customer orders two notebooks. The client sends:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-P42-501

{"sku":"P-42","quantity":2}
```

The server checks permissions, validates the payload, fetches **current** price and stock, and creates the order if valid. When creation succeeds:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/O-501
Cache-Control: no-store

{"id":"O-501","status":"pending_payment","total":240000,"currency":"VND"}
```

Here request–response fits if basic order creation **can finish quickly within the deadline**. The client can immediately confirm "Order `O-501` has been created". However, **`201 Created` does not mean paid or delivered**; the `pending_payment` field expresses business state.

If stock is insufficient, the hypothetical API may return `409 Conflict` with error info. If the payload is structurally invalid, `400 Bad Request` may fit; `422 Unprocessable Content` is often used for syntactically valid content that cannot be processed per published rules. The exact choice must be consistent in the contract.

**The `Idempotency-Key` header in the example does not prevent duplicates on its own.** It works only if the API supports storing keys, matching contents, scope, and expiration windows. The need for this mechanism does not vanish when using asynchronous communication.

## 6. Signs Direct Request–Response Is Becoming a Poor Fit

| Symptom | Risk of keeping a single request waiting | Direction to consider |
|---|---|---|
| Work exceeds client/gateway timeouts | Client times out even though server may still process | `202` + job ID, polling/webhook |
| Receiver is frequently offline in batches | Direct calls fail, requiring manual retries | Durable queue |
| Multiple services must receive the same event | Producer depends on each subscriber's response time | Pub-sub/event bus |
| Every change must be pushed immediately to browsers | Short polling creates repeated requests and overhead | SSE/WebSocket depending on data direction |
| Long or continuously generated data streams | Waiting for the entire body slows response and consumes memory | Streaming/backpressure |
| Deep chain A → B → C → D | Latency adds up, one service's failure cascades across the chain | Split steps, cache, queue, orchestration, or fallback |
| Need guaranteed eventual result even if caller leaves | Dropped HTTP connection makes client lose context | Job resource, durable store, correlation ID |

Do not switch to a queue by default simply because a request is slow. If the fault is an unoptimized query, missing index, or congested connection pool, **changing communication models will not make server resources faster on their own**. Analyze latency and contracts before changing architecture.

## 7. The `202 Accepted` + Job Resource Pattern: Decoupling Waiting from Processing

When report generation takes several minutes, a single request–response exchange can **simply confirm the server accepted the request**:

```http
POST /v1/reports HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: report-2026-11-user7

{"month":"2026-11","format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/jobs/J-42
Cache-Control: no-store

{"jobId":"J-42","status":"queued"}
```

**`202 Accepted` does not confirm the report has finished generating.** The example API chooses to return a job ID and tracking URI, yet HTTP does not force every `202` response to contain the same schema or `Location`. Those rules must live in the API contract.

The client continues querying:

```http
GET /v1/jobs/J-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"J-42","status":"running","progress":60}
```

Upon completion, the body can become:

```json
{
  "jobId": "J-42",
  "status": "completed",
  "resultUrl": "/v1/reports/R-42/download"
}
```

### Interaction Sequence

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API
    participant Q as Job store / queue
    participant W as Worker
    C->>A: POST /reports
    A->>Q: Persist job J-42 durably
    A-->>C: 202 Accepted + J-42
    W->>Q: Pick up job
    W->>W: Generate report
    C->>A: GET /jobs/J-42
    A-->>C: 200 + running
    W->>Q: Update completed and result
    C->>A: GET /jobs/J-42
    A-->>C: 200 + completed + resultUrl
```

The decisive part of the design is **persisting the job durably before promising receipt**. If the API returns `202` after placing the job only in RAM and the process dies, the user has an ID while the work is lost. You must define states `queued`, `running`, `completed`, `failed`, `cancelled` (if any), result retention, access permissions, and stuck-job handling.

### When Polling Is a Reasonable Choice

Polling works well when the client actively needs to check status, task volume is not excessive, and detecting completion after a slight delay is acceptable. The client should:

1. Read the status and stop immediately upon reaching a terminal state.
2. Wait a sufficiently long interval between polls; optionally back off gradually while unfinished.
3. Set an overall deadline and maximum poll count.
4. Respect `Retry-After` if the API returns an appropriate hint.
5. Enforce authorization on the job resource and avoid leaking other users' results.

## 8. Durable Queues: Accepting Work Even When Workers Are Unavailable

An invoicing system does not need to force the Order service to call the Billing service directly during order creation. The Order service can **enqueue the request**, and a worker processes it when capacity is available:

```mermaid
flowchart LR
    C["Client"] -->|HTTP POST /orders| O["Order API"]
    O -->|"Write order + safe event/task"| Q[("Durable queue")]
    Q --> W["Billing worker"]
    W --> B[("Billing DB")]
    O -->|"201 Created or 202 per contract"| C
```

With a durable queue, a temporarily paused worker does not force the producer to wait for it to finish. **Yet what the API returns to the client must accurately express the level of commitment**:

- `201 Created` can fit if the order resource was genuinely created and invoicing is a downstream step.
- `202 Accepted` fits if the API merely accepted an order-creation job whose order creation is not yet guaranteed complete.
- Having a publisher receive a broker **ack confirming message receipt** does not mean **the consumer finished the business work**.

### What Do Queues Solve and What Do They Not?

| Strengths | Costs/risks to manage |
|---|---|
| Decouples producer from whether workers are online | Requires operating a broker and monitoring backlog |
| Can buffer work while workers are temporarily down | Requires retention, capacity, and dead-letter policies |
| Smooths processing pace at consumers | Can introduce latency and temporary inconsistency across services |
| Retries on transient processing errors | Consumers can receive duplicate messages → need **idempotent handlers** |
| Scales out multiple workers | Processing order and resource contention are not automatically guaranteed |

Many brokers/subscription modes provide **at-least-once delivery** by configuration: a message can be redelivered if an ack is lost or a consumer dies after writing data yet before acking. Consumers must tolerate **duplicates**. "Exactly once" at delivery or full business level is a complex guarantee and must not be assumed merely from using a queue.

### Transactional Outbox

If the Order API writes the order to a database and publishes a message to a broker in two separate operations, a failure window exists: **the order was written but the event was not published**, or the event was published yet the order transaction rolled back. The **transactional outbox** pattern solves this by writing both the business data and the event record in **the same database transaction**, after which a relay forwards events to the broker and can retry.

The relay can still emit duplicate events, so consumers still need deduplication. Outbox improves event-publishing reliability, yet does not create an atomic transaction across every consuming service.

## 9. Publish–Subscribe: One Event for Multiple Interested Parties

When an order is paid, multiple services may need to know: shipping, billing, email, analytics. If the Payment service calls each service sequentially over HTTP, it becomes directly coupled to every party.

With publish–subscribe, the Payment service emits an `OrderPaid` event:

```mermaid
flowchart LR
    P["Payment service"] -->|"OrderPaid event"| E[("Event bus / topic")]
    E --> S["Shipping consumer"]
    E --> B["Billing consumer"]
    E --> N["Notification consumer"]
    E --> A["Analytics consumer"]
```

Subscribers can be deployed and scaled more independently, depending on the broker. However, an event may arrive multiple times or out of order; producers and consumers must have a clear contract:

```json
{
  "eventId": "evt_501_paid",
  "type": "OrderPaid",
  "version": 1,
  "occurredAt": "2026-11-29T08:00:00Z",
  "orderId": "O-501",
  "paymentId": "pay-71"
}
```

This is an illustrative schema. Consumers need to distinguish `eventId` (to avoid duplicate processing) from `orderId` (the business resource identifier), verify the source, validate schema versions, and handle late-arriving events.

**Queues and pub-sub can appear together:** a topic broadcasts to multiple consumer groups; within each group, a queue or consumer-group mechanism distributes load. Exact behavior depends on the broker. Never assume every broker offers identical ordering, retention, or replay guarantees.

### Event or Command?

This is a key distinction in design:

- **Command:** "Create an invoice for order `O-501`", typically with one party responsible for executing it.
- **Event:** "Order `O-501` was paid", describing **something that happened** and consumable by multiple parties.

Naming messages after things that occurred reduces coupling to subscribers' internal intent. An event should not mean "the receiver must do X right away" unless the contract explicitly assigns that responsibility.

## 10. Webhooks: Receiving Notifications from Another System Over HTTP

Webhooks fit **backend-to-backend** integration when a service provider proactively calls an endpoint registered by the receiver. For example, a payment gateway sends outcome events to the store's API:

```mermaid
sequenceDiagram
    autonumber
    participant S as Payment gateway
    participant W as Store webhook endpoint
    participant D as Database / queue
    S->>W: POST /webhooks/payments + event
    W->>W: Verify signature, timestamp, eventId
    W->>D: Record event durably
    W-->>S: 204 No Content
    Note over D: Process order update independently
```

A webhook **is still HTTP request–response**, differing only in which side plays the client role in the callback call. The payment system (sender) is the client to the store's webhook URL (receiver); the receiver returns a status so the sender knows **event delivery** succeeded per contract.

Sample request:

```http
POST /webhooks/payments HTTP/1.1
Host: shop.example
Content-Type: application/json
X-Event-Id: evt_501_paid
X-Event-Timestamp: 1795939200
X-Signature: <signature>

{"eventId":"evt_501_paid","type":"OrderPaid","orderId":"O-501"}
```

Those `X-*` headers are strictly **example conventions**, not standard HTTP headers shared by every provider. Each payment provider has its own signature scheme and event format.

### Safe Webhook Principles

1. **Authenticate the sender:** verify HMAC/digital signatures per provider docs over the **raw body** and specified fields; do not trust self-asserted external headers.
2. **Prevent replay:** check timestamps, validity windows, and unique `eventId`.
3. **Prevent duplicate processing:** store processed events; providers may resend the same event when they fail to receive an ack.
4. **Ack quickly after durable receipt:** return `2xx` per contract once reliably persisted so events are not lost; offload heavy processing to a job/queue.
5. **Use HTTPS and bound inputs:** do not log secrets; enforce payload size limits and schema validation.
6. **Do not trust ordering:** a single order may receive multiple events out of emission order; check current state and valid state transitions.

**A `204` response from a webhook may only confirm the receiver recorded the event**, not that all invoicing or shipping work is complete. Sender and receiver must agree on the meaning of `2xx` codes and retries upon `5xx`/timeouts.

## 11. Polling and Long Polling: Two Ways Clients Ask for Updates

**Standard polling:** the client sends `GET` at intervals to query status:

```text
GET /v1/jobs/J-42 → 200 {"status":"running"}
wait
GET /v1/jobs/J-42 → 200 {"status":"running"}
wait
GET /v1/jobs/J-42 → 200 {"status":"completed"}
```

Pros: simple, uses standard HTTP infrastructure. Cons: many requests return the same result, especially with tight intervals or thousands of clients.

**Long polling:** the client sends a request, and the server may hold the request open up to a timeout waiting for a change. When a change occurs or the timeout expires, the server returns a response; the client sends another request if it still wants to listen. It still uses **separate request–response turns**, yet reduces useless calls when changes are infrequent.

| Criterion | Short polling | Long polling |
|---|---|---|
| Request count when updates are sparse | Can be high | Usually lower |
| Latency to detect changes | Depends on interval | Can be lower when server responds immediately on change |
| Server holding requests open | Not needed | Yes, needs timeout and resource management |
| Client implementation | Easy | Needs request loop and reconnect control |
| Proxy infrastructure | Usually straightforward | Must check proxy timeouts and buffering |

In both approaches, the client should limit concurrent requests, avoid two polling loops running after a reconnect, and stop when the user leaves the screen or the job reaches a terminal state.

## 12. SSE: Server Sends Multiple Updates Over One HTTP Response

For report progress needing to update in a browser, **Server-Sent Events (SSE)** lets the server stream one-way events to the client:

```http
GET /v1/jobs/J-42/events HTTP/1.1
Host: api.shop.example
Accept: text/event-stream

```

Abbreviated response:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

id: 101
event: progress
data: {"jobId":"J-42","progress":35}

id: 102
event: progress
data: {"jobId":"J-42","progress":80}

id: 103
event: completed
data: {"jobId":"J-42","resultUrl":"/v1/reports/R-42/download"}

```

In SSE, the body **is not a single JSON**; it is a sequence of records in `text/event-stream` format, each record separated by a blank line. The connection can remain open for a long time, and the client processes events over time without waiting for the response to finish.

Browsers provide the `EventSource` API:

```javascript
const source = new EventSource("/v1/jobs/J-42/events");

source.addEventListener("progress", event => {
  const data = JSON.parse(event.data);
  console.log("Progress:", data.progress);
});

source.addEventListener("completed", event => {
  const data = JSON.parse(event.data);
  console.log("Download report at:", data.resultUrl);
  source.close();
});

source.onerror = () => {
  console.log("SSE connection interrupted; check reconnect policy");
};
```

**SSE fits server → client streams** like progress, live prices, or notifications. In browsers, `EventSource` has built-in reconnect behavior per spec; the server can use event IDs and handle `Last-Event-ID` to support resumption, yet **replaying missed events does not happen automatically** unless the backend stores them. Consider authentication/cookies, connection limits, proxy buffering, heartbeats, and cleanup when the client leaves the page.

SSE is the clearest example showing **HTTP is not limited to a single short JSON response**.

## 13. WebSocket: When Both Sides Need Frequent Exchange

When an app has chat, collaborative dashboards, or real-time games, both client and server may need to send messages proactively without creating a new HTTP request for each change. **WebSocket** provides a bidirectional communication channel once the connection is established using the proper handshake.

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser
    participant S as WebSocket server
    C->>S: Establish WebSocket via HTTP handshake
    S-->>C: WebSocket connection accepted
    C->>S: Message: subscribe order O-501
    S-->>C: Message: payment_pending
    S-->>C: Message: payment_completed
    C->>S: Message: acknowledge update
```

| Criterion | Standard HTTP request–response | SSE | WebSocket |
|---|---|---|---|
| Primary communication direction | Client requests, server responds | Server → client over streaming response | Bidirectional |
| Lifecycle | Typically per exchange; connections can be reused | Long-lived open HTTP response | Long-lived two-way channel |
| Common browser API | `fetch` | `EventSource` | `WebSocket` |
| Suitable use cases | Lookups, resource creation, short commands | Progress, feeds, notifications | Chat, collaboration, high-frequency two-way interaction |
| Guaranteed delivery across disconnects | Not built-in for business logic | Replay must be designed if required | Ack/replay must be designed if required |

WebSocket **does not inherently solve durability, business ordering across reconnects, security, or exactly-once delivery**. You still need handshake authentication, per-message-type authorization, connection management, heartbeats, reconnects, rate limiting, and state resynchronization when clients come back online.

## 14. HTTP Streaming and Large Payloads

Not every data stream needs SSE or WebSocket. When a server exports a large file, the client can receive **parts of a single HTTP response body** incrementally. Example report download:

```http
GET /v1/reports/R-42/download HTTP/1.1
Host: api.shop.example
Accept: text/csv

```

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="report.csv"

orderId,total
O-501,240000
O-502,120000
```

The snippet shows illustrative content, **not the literal chunk-transfer mechanism**. In HTTP/1.1, body framing can use content length or chunked transfer encoding per rules; in HTTP/2 and HTTP/3, it uses stream frames. An application can read and process data incrementally rather than buffering the entire file in memory.

Streaming requires attention to **backpressure**, memory, timeouts, cancellation, mid-stream failures, integrity verification, and resuming downloads if supported by the protocol/contract. **Reading the body incrementally** does not mean the server offloaded work to a background job: an HTTP response can be streamed while the server generates data on the fly.

## 15. Designing Deadlines, Timeouts, and Retries Across Each Link

Choosing a communication pattern must account for **acceptable wait times**:

```mermaid
flowchart LR
    C["Client deadline"] --> G["Gateway timeout"]
    G --> A["Application budget"]
    A --> D["Database / downstream budget"]
```

In a synchronous call, if the gateway waits only briefly while a worker needs minutes, the client may receive `504 Gateway Timeout` before the server finishes. In that case, `202` + a job resource is usually clearer than extending timeouts indefinitely.

Practical rules:

- **Connection timeout** and **overall request timeout** are not necessarily the same. Set an overall deadline and allocate budgets for downstream calls.
- **Conditional retries:** `GET` usually has idempotent semantics; order-creating `POST` requires deduplication or result lookup before retrying.
- **Exponential backoff + jitter:** prevent many clients retrying simultaneously from overloading the server.
- **Circuit breakers/bulkheads** can reduce failure propagation in direct dependency chains; tune them based on real behavior.
- **Queue backlog and message age** are also forms of latency; decoupling processing does not eliminate SLA responsibility.
- **Limit concurrency** at clients, brokers, and workers to avoid flooding downstream systems.

### Distinguishing With Response vs. Without Response

| Observation | What is known for sure | Risk |
|---|---|---|
| `200 OK` for `GET` | Server/cache returned representation per HTTP | Body still needs schema and freshness validation |
| `201 Created` for `POST` | Server reports resource was created | Downstream business step may still be pending |
| `202 Accepted` | Server accepted request for processing | Final job may still fail |
| `409 Conflict` | Server rejected due to state conflict per API | Need to refresh data / resolve conflict |
| `429 Too Many Requests` | Rate limited | Must slow down and consider `Retry-After` |
| `503 Service Unavailable` | HTTP response received reporting service temporarily unavailable | Aggressive retries can worsen the outage |
| `504 Gateway Timeout` | Gateway sent HTTP response after waiting too long for upstream | Upstream may have executed partially or fully |
| Client timeout, DNS/TLS error | Possibly **no HTTP status** | Cannot conclude whether request reached server or was processed |
| Broker acked message | Broker accepted message per broker semantics | Consumer may not have finished yet |

**HTTP does not automatically guarantee exactly-once** whether using request–response or webhooks. Brokers do not automatically make business logic exactly-once either. For critical commands, design transactions, idempotency, status lookup capability, and reconciliation mechanisms.

## 16. Caching, Content Negotiation, and Redirects Still Influence the Choice

Three HTTP mechanisms often cause calls to be measured or understood incorrectly:

### Caching Can Respond Without Hitting Origin

`GET` response has:

```http
Cache-Control: private, max-age=30
ETag: "p42-v4"
```

If the cached copy is fresh enough, the client can receive the representation from cache. When needing to revalidate:

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "p42-v4"

```

If the corresponding copy has not changed, the server returns `304 Not Modified` **with no body** and the cache reuses the stored copy. `no-cache` allows storing yet requires revalidation before use, unlike `no-store`, which forbids storing. Caching usually suits reads, yet must not replace inventory checks during order creation.

### Content Negotiation Alters the Received Representation

A request with `Accept: application/json` and `Accept-Language: vi` may receive Vietnamese JSON; another client picks `text/html` if supported by the server. The server declares the `Content-Type` of the actual returned content and can use `Vary` so caches distinguish variants. `406 Not Acceptable` and `415 Unsupported Media Type` solve different problems: the format of the **response the client wants** versus the format of the **request body the server accepts**.

### Redirects Can Generate Extra Requests

A `307 Temporary Redirect` response with `Location` requires the client to preserve method/body if following the redirect; `308` is similar but indicates a permanent move. `303 See Other` typically leads to a `GET`. When automatically following redirects, a library may issue multiple requests before the app sees the final result. With `POST` or credentials, control redirects and never forward tokens to an untrusted origin.

**Do not switch to a queue just because you saw two requests in the Network tab:** one application-level call can involve redirects, CORS preflights, or cache revalidations. Analyze the nature of those requests first.

## 17. A Combined Architecture: HTTP, Queues, Webhooks, and SSE

Let's bring this together into an ordering, payment, and status-update workflow:

```mermaid
sequenceDiagram
    autonumber
    actor U as Customer
    participant C as Browser
    participant O as Order API
    participant Q as Event queue
    participant P as Payment provider
    participant W as Webhook receiver
    U->>C: Click place order
    C->>O: POST /v1/orders
    O-->>C: 201 + O-501 pending_payment
    O->>Q: OrderCreated
    Note over Q: Worker processes next step
    P->>W: POST webhook OrderPaid
    W->>Q: Record payment event
    W-->>P: 204 after durable receipt
    Q->>O: Consumer updates order status
    C->>O: GET /v1/orders/O-501 or subscribe SSE
    O-->>C: Status paid
    C-->>U: Display payment successful
```

In this flow, each pattern has its own job:

| Step | Pattern | Why |
|---|---|---|
| Reading and creating order | HTTP request–response | Client needs ID and quick resource creation outcome |
| Internal post-order work | Queue/event | Avoids waiting on all dependent services during order creation |
| Receiving payment gateway outcome | Webhook over HTTPS | Provider proactively notifies the store's backend |
| Updating open application | Polling or SSE | Browser learns final outcome instead of guessing from order-creation response |
| Checking after browser disconnect | `GET /v1/orders/O-501` | Querying the current resource is the source of truth to resync |

**Key point:** to tell the user "payment successful", the app needs a reliable result from payment/order state. Never infer it from `POST /orders` having returned `201` or a webhook being sent without verification.

In system diagrams, also nail down transaction boundaries, state ownership, duplicate-event handling, cancellations, refunds, and reconciliation when two services are out of sync.

## 18. Java Practice: Receiving an HTTP Response Quickly, Then Tracking the Job

The following example uses Java 11+ `HttpClient` and assumes API `POST /v1/reports` returns `202` with `Location` pointing to the job URI. The code only illustrates **reading status and headers semantically**, and cannot actually call `api.shop.example`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class AsyncJobStarter {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        URI endpoint = URI.create("https://api.shop.example/v1/reports");
        HttpRequest request = HttpRequest.newBuilder(endpoint)
            .timeout(Duration.ofSeconds(10))
            .header("Accept", "application/json")
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"month\":\"2026-11\",\"format\":\"csv\"}"))
            .build();

        // A blocking call on the client can still start a background job on the server.
        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 202) {
            String location = response.headers()
                .firstValue("Location")
                .orElseThrow(() ->
                    new IllegalStateException("API did not return job URI"));

            URI jobUri = endpoint.resolve(location);
            System.out.println("Job accepted. Tracking URI: " + jobUri);
            // Save URI and use GET at a sensible interval; do not poll forever.
        } else {
            System.out.println("HTTP status: " + response.statusCode());
            System.out.println("Body: " + response.body());
        }
    }
}
```

In Java:

- `client.send()` **blocks the calling thread** until the call finishes, yet a `202` response allows server-side business processing to **continue in the background**.
- `client.sendAsync()` returns a `CompletableFuture` and lets the program keep working while waiting for the response. Changing how the client waits does not change the meaning of `202`.
- If the server returns `404/409/503`, Java normally still returns an `HttpResponse` containing the status; on DNS/TLS/timeout, the call may throw an exception.
- When resolving `Location` for tracking requests, real apps must validate the destination, permissions, and avoid sending credentials to unfamiliar origins.

If the job-creation `POST` request times out **before receiving `202`**, the client needs a lookup mechanism by request ID or idempotency to avoid creating two identical jobs. Never automatically retry indefinitely.

## 19. Practice with curl and Developer Tools

The endpoints below are **examples only**, not live systems. When practicing, replace them with an authorized environment.

**Look up product and view status/headers/body:**

```bash
curl -i 'https://api.shop.example/v1/products/P-42?currency=VND' \
  -H 'Accept: application/json'
```

**Start a job:**

```bash
curl -i 'https://api.shop.example/v1/reports' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: report-demo-42' \
  --data '{"month":"2026-11","format":"csv"}'
```

**Query job status at the received URI:**

```bash
curl -i 'https://api.shop.example/v1/jobs/J-42' \
  -H 'Accept: application/json'
```

`curl -i` displays status and headers, including `Location` and `Retry-After` if present. `curl -v` helps observe connection setup, TLS, HTTP version, and redirects; mask tokens/cookies before sharing logs.

In the browser's Network panel, inspect how many requests a single user action actually creates: job initiation, polling, CORS preflight, redirects, representation downloads, or SSE connections. Check timing, status, and Response/Preview to understand why the UI shows "Processing" even though the initial request returned `202`.

### Three Metrics to Measure

| Metric | What it tells | Why it matters |
|---|---|---|
| **HTTP response latency** | Time from request to response for a single exchange | Shows whether Q&A APIs meet deadlines |
| **End-to-end completion latency** | Time from client request until the business process truly completes | With `202`/queues, can be many times larger than response latency |
| **Queue depth / oldest message age** | Number of queued jobs and age of the oldest message | Detects backlogs even when the API returns `202` very quickly |

For webhooks/events, also track duplicate-processing rate, retries, dead letters, and lag from when the event occurred until the consumer updated state.

## 20. Common Architectural Mistakes

| Misconception or wrong choice | Why it causes problems | How to fix |
|---|---|---|
| "Every interaction must use a REST API and wait for the final result." | Long tasks hold connections open and time out easily | Keep requests only for immediate responses; split out jobs if needed |
| "Using `sendAsync()` means the server processes in the background." | Client-side async only changes how the client waits | Design `202`/queues/jobs on the server if truly needed |
| "Returning `202` means the work is done." | `202` only confirms acceptance | Provide a job ID and terminal states |
| "Queues guarantee processing exactly once." | Delivery/acks can cause duplicates | Idempotent consumers, transactions, and reconciliation |
| "A webhook returning `204` means all downstream work is finished." | Usually only acks event receipt | Define clear ack and background processing contracts |
| "SSE/WebSocket always retain event history." | Live connections do not automatically create durable logs | Design event IDs and replay/resync if required |
| "Polling every 100 ms is better." | Increases load and redundant requests | Tune intervals/backoff and measure actual need |
| "Using streaming means no timeouts are needed." | Long-lived connections can still drop | Heartbeats, reconnects, resource limits |
| "Client timeout means the server did not write data." | Response could be lost after commit | Status lookup / deduplication |
| "Pushing through a queue definitely makes the system faster." | Processing time and backlogs still exist | Measure end-to-end latency, capacity, and SLAs |

## 21. Scenario Exercises and Suggested Answers

### Scenario A — Inventory Lookup

A product page needs to display price and quantity, and the server usually responds within a short time. Which pattern should we start with?

**Hint:** HTTP `GET` request–response. Can be cached per policy, yet stock conditions must be re-verified at the order-placement step. Choose timeouts, handle `404/5xx`, and validate schema.

### Scenario B — 10-Minute Report Generation

A user requests a report, closes the browser, and comes back the next day to download it. Should we hold one HTTP request open for 10 minutes?

**Hint:** Usually use `202 Accepted` + a durably stored job ID + a result-lookup endpoint; queue/worker if needed. Closing the browser does not lose the job. Include failed/expired states.

### Scenario C — One Event for Four Services

After payment, the system needs to notify Shipping, Billing, Email, and Analytics; services may be offline at different times.

**Hint:** Publish–subscribe/event bus with appropriate retention or a durable fan-out mechanism. Design schema versioning, idempotent consumers, retries, and backlog observability.

### Scenario D — Payment Partner Reports Outcome

The payment gateway does not know when the customer still has the browser open; the store needs to receive the payment outcome reliably.

**Hint:** An HTTPS webhook between the two backends can fit. Verify signatures, prevent replay/duplicates, persist durably, ack quickly, and process in the background. The browser queries order status or receives SSE afterward.

### Scenario E — Progress Updates in the Browser

The server only needs to push progress updates to the browser whenever the percentage changes; the browser does not need to send continuous two-way data.

**Hint:** SSE is a fitting choice. Polling may still suffice if frequency is low; WebSocket is unnecessary solely for receiving one-way updates.

### Scenario F — Two-Way Chat

Clients need to send and receive messages continuously with low latency.

**Hint:** WebSocket can be appropriate; however, design authentication, acks, reconnects, and history synchronization if business rules require zero lost messages.

### Scenario G — Timeout After Placing an Order

Client calls `POST /orders`, server creates the order, then the response is lost. Does switching from blocking to `sendAsync()` eliminate duplicate orders?

**Hint:** No. How the client waits does not change whether the request already committed. A server-supported idempotency key or status lookup before resending is required.

### Scenario H — Duplicate Webhook Delivery

The receiver persisted the event and then crashed before returning `204`. The provider resends the same event.

**Hint:** This is expected behavior under retry mechanisms. The receiver must store/deduplicate by `eventId`, return the ack per contract, and avoid executing business logic twice.

### Scenario I — Very Fast `202` Yet Customers Still Wait Long

The job-initiation API always responds in 50 ms; reports sometimes take an hour due to backlog. Is the API meeting user expectations?

**Hint:** Cannot look solely at HTTP latency. Measure end-to-end completion time, queue age, worker capacity, and SLA commitments.

### Scenario J — One Request Needing Two Services

To return a final price, the Order API must query promotions and inventory. When a downstream fails, should it return a fake success?

**Hint:** Only use fallbacks if business rules allow and the contract publishes it. If the result is mandatory and cannot be verified, return an error or accept background processing with a clear status; never pretend "order placed successfully".

## 22. Checklist for Choosing a Communication Pattern

1. **Immediate outcome:** does the client need to know success/failure right away to proceed?
2. **Deadlines:** does processing time fit reliably inside client, gateway, and downstream timeout budgets?
3. **Availability:** must the receiver be online when the request arrives, or must work be stored for later processing?
4. **Recipient count:** one consumer or multiple independent subscribers?
5. **Data direction:** Q&A, one-way server → client, continuous two-way, or backend-to-backend notification?
6. **Durability:** does the work/event need persistence, replay, retries, dead-lettering, and reconciliation?
7. **Outcome semantics:** what do `200/201/202`, job status, broker ack, and webhook `2xx` actually confirm?
8. **Repeat safety:** are idempotency, deduplication, schema versioning, and valid state-transition checks in place?
9. **HTTP semantics:** do URL, method, headers, body, content negotiation, caching, redirects, and authorization match the contract?
10. **Transport errors:** are HTTP responses separated from DNS/TLS/timeouts without a response; is there a status-lookup plan when outcomes are ambiguous?
11. **Load and operations:** are concurrency limits, backlogs, connections/streams, heartbeats, backpressure, and secret-safe logs/traces in place?
12. **Business observability:** is **end-to-end** completion time measured rather than just HTTP response time?

**Key takeaway:** use **HTTP request–response** when one client needs a clear answer from one server within a reasonable wait time. When work is long-running, **return `202` and track a job**; when work must be accepted durably or events broadcast to multiple parties, consider **queues and publish–subscribe**; when outcomes must be pushed, consider **webhooks, SSE, or WebSockets** according to direction and client type. These models are not mutually exclusive. What decides is the contract around **when receipt occurred, when completion truly occurred, how duplicates are handled, and how to recover when the network or a service fails**.
