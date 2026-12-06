# Completion Notifications via Webhook or SSE Under a Separate Contract

## 1. The Problem: The Job Was Accepted, When Does It Finish?

A REST API accepts a request to generate a large report:

~~~http
POST /api/v1/reports HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: report-intent-729

{"reportType":"SALES","from":"2026-11-01","to":"2026-11-17"}
~~~

Rendering takes several minutes. Holding the HTTP request open until completion risks client timeouts, long-lived proxy connections, and difficult retry coordination. The right design is to **accept the request, create a task resource, and return 202 Accepted**, then process in the background.

~~~http
HTTP/1.1 202 Accepted
Location: /api/v1/operations/op-729
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op-729",
  "status": "PENDING",
  "statusUrl": "/api/v1/operations/op-729"
}
~~~

Then a new question arises: **how does the client learn when the task finishes without polling constantly?** Two common mechanisms are:

- **Webhooks:** the server actively sends an HTTP POST to a receiving system's endpoint upon completion; suited for **server-to-server**.
- **Server-Sent Events (SSE):** the client keeps an HTTP connection open receiving **text/event-stream** messages from the server; suited for open web UIs.

This lesson, **“Completion Notifications via Webhook or SSE Under a Separate Contract,”** belongs to the **Asynchronous Processing** chapter of the `INTEGRATION_API_REST` module. It focuses on designing REST contracts with clear states, notifications that preserve correctness, authentication/authorization, retries, and testing with Java/Spring.

After this lesson, you will know how to design an **operation resource**, define the **202 → terminal state** boundary, choose between webhooks and SSE, specify event envelopes and safe delivery, implement retries/deduplication, build Spring MVC endpoints, and test dropped connections or duplicate deliveries.

## 2. The Operation Resource Is the Source of Truth; Notifications Are Just Signals

Whether using webhooks or SSE, expose a readable **status resource**:

~~~http
GET /api/v1/operations/op-729 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

While running:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "op-729",
  "status": "RUNNING",
  "createdAt": "2026-11-18T09:00:00Z",
  "updatedAt": "2026-11-18T09:01:00Z"
}
~~~

Upon successful completion:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "op-729",
  "status": "SUCCEEDED",
  "completedAt": "2026-11-18T09:03:20Z",
  "result": {"href":"/api/v1/reports/r-482"}
}
~~~

On failure, use **status=FAILED** with a safe business error code; when cancelled per policy, use **CANCELLED**. A compact state set:

~~~text
PENDING -> RUNNING -> SUCCEEDED
                   -> FAILED
PENDING/RUNNING    -> CANCELLED (if cancellation is supported)
~~~

**202 does not promise the work will eventually succeed**. It confirms the request was accepted for processing; you still need ways to query final outcomes, error conditions, operation retention limits, and retry options. When GETting a business-failed operation, the server can still return **200 OK** because reading the status resource succeeded; **FAILED** lives in JSON rather than turning GET into HTTP 500.

**Key invariant:** webhooks/SSE are not the sole authoritative data source. Clients can miss notifications; after receiving a notification, clients can still **GET the operation** to sync state or fetch a properly scoped result link. Even if the notification channel fails, the operation resource must remain queryable for its published retention period.

## 3. A Shared Completion Event Contract Across Both Channels

Do not give webhooks one event semantics and SSE another. Both can share a consistent **event envelope**:

~~~json
{
  "eventId": "evt-9472",
  "type": "operation.finished",
  "schemaVersion": 1,
  "operationId": "op-729",
  "sequence": 4,
  "status": "SUCCEEDED",
  "occurredAt": "2026-11-18T09:03:20Z",
  "operationUrl": "/api/v1/operations/op-729",
  "result": {
    "href": "/api/v1/reports/r-482"
  }
}
~~~

| Field | Recommended rule |
| --- | --- |
| **eventId** | Stable ID for one **logical event**, used to prevent duplicate processing. |
| **type** | Stable event type name; **operation.finished** applies to terminal states. |
| **schemaVersion** | Payload contract version, supporting backward-compatible changes. |
| **operationId** | Links back to the task returned by 202. |
| **sequence** | Monotonically increasing per **operation**, helping detect stale events and gaps. |
| **status** | One of **SUCCEEDED**, **FAILED**, or **CANCELLED** matching final state. |
| **occurredAt** | Timestamp when the event occurred as recorded by the server, in clear UTC/offset format. |
| **operationUrl** | Where to query the source of truth; must enforce authorization when called. |
| **result** | Included only when appropriate and authorized to disclose. |

For FAILED, return a stable **errorCode** rather than stack traces or internal system details. Never embed download tokens, customer data, or secrets in an event merely to save a GET call.

**Event ID differs from delivery attempt ID.** The same event may be sent to a webhook three times; all three attempts **keep the exact same eventId**, even with different timestamps and signatures. With SSE, replaying the same event after reconnect also preserves a stable **id** so the client detects duplicates.

If an operation emits multiple progress events, define **operation.progress** and sequence numbers explicitly; this lesson focuses on **operation.finished** to avoid promising a real-time progress stream unnecessarily.

## 4. Choosing Webhook, SSE, or Polling?

| | Webhook | SSE | GET polling |
| --- | --- | --- | --- |
| Who opens connection? | API sends POST to receiver | Client opens and holds GET | Client calls GET periodically |
| Best suited for | Backend-to-backend integration | Open web UIs | Fallbacks or simple apps |
| On disconnect | Sender does bounded retries, receiver deduplicates | Reconnect and replay if backed by event store | Read state once back online |
| Main risks | HMAC, SSRF, retries, and secrets | Authz, CORS, proxy timeouts, open connections | Rate limits, polling intervals |

You can support **both webhooks and SSE** for the same operation, while **GET operation** remains the final source of truth. Neither channel guarantees exactly-once delivery on its own; retry/replay policies and idempotent handling must be published.

## 5. Webhooks: Decoupling Subscription Contracts from Async Operations

Do not let every report-creation POST pass an arbitrary **callbackUrl** and force the server to call it. That widens the **SSRF** surface and complicates permissions, signing secrets, and retry policies.

A cleaner contract uses a dedicated subscription resource:

~~~http
POST /api/v1/webhook-subscriptions HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "endpointUrl": "https://partner.example/hooks/operations",
  "eventTypes": ["operation.finished"]
}
~~~

The server verifies subscription creation permissions, destination URL, and ownership verification, then returns:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/webhook-subscriptions/sub-27
Content-Type: application/json

{
  "id": "sub-27",
  "status": "PENDING_VERIFICATION",
  "eventTypes": ["operation.finished"]
}
~~~

Once the endpoint is verified, the subscription can transition to **ACTIVE**. Webhook signing secrets must be provisioned/rotated over secure channels, shown once per policy, and never transmitted inside event payloads.

**A subscription belongs to an authenticated tenant/account.** Do not let a user in T1 subscribe to events for T2's operations. When permissions or subscriptions are revoked, delivery workers must stop delivering per policy; queued events must also re-check scope before sending.

### Callback URLs and SSRF

Allow only **HTTPS**, verify endpoint ownership, block loopback/private/link-local/metadata IPs and internal targets both at **registration and at actual connection time** (DNS rebinding). Restrict DNS, redirects, IPv4/IPv6, timeouts, response sizes, and outbound egress. Never use an arbitrary per-request `callbackUrl` as an unchecked POST target.

## 6. Delivering a Completion Webhook

After the operation transitions to **SUCCEEDED** and the event is durably saved, the delivery worker sends an HTTP POST:

~~~http
POST /hooks/operations HTTP/1.1
Host: partner.example
Content-Type: application/json
X-Webhook-Id: evt-9472
X-Webhook-Timestamp: 2026-11-18T09:03:21Z
X-Webhook-Subscription: sub-27
X-Webhook-Signature: sha256=<base64-hmac>

{
  "eventId": "evt-9472",
  "type": "operation.finished",
  "schemaVersion": 1,
  "operationId": "op-729",
  "sequence": 4,
  "status": "SUCCEEDED",
  "occurredAt": "2026-11-18T09:03:20Z",
  "operationUrl": "/api/v1/operations/op-729",
  "result": {"href":"/api/v1/reports/r-482"}
}
~~~

The header names and signature scheme above are **this example API's own contract**, not mandatory standards used by all webhook providers.

The receiver should **verify the signature, validate the event, durably save it to an inbox/queue**, and ACK quickly:

~~~http
HTTP/1.1 204 No Content
~~~

A 2xx response from the receiver means **the event was accepted under the webhook delivery contract**, **not that the original job just succeeded**. Job success or failure is conveyed in the **status** of the event or operation resource.

### Retries and Timeouts

A sample policy:

| Webhook delivery outcome | Sender behavior |
| --- | --- |
| Receiver returns **2xx** | Mark delivery succeeded; no further active retries |
| Timeout/connection reset | Outcome **unknown**; retry with **same eventId** |
| Receiver returns **429** or **5xx** | Bounded retry with backoff + jitter; honor Retry-After when applicable |
| Receiver returns **400/401/403/404** | Usually treated as config/payload/permission error, do not retry blindly; classify per contract |
| Max attempts or retention exceeded | Move to dead-letter/failed-delivery, alert, and provide controlled replay |

Even if the receiver **committed the event** and returned 204, the response can be lost on the network, causing the sender to retry. Therefore the receiver must **deduplicate by subscriptionId + eventId** or an equivalent key. “Exactly-once delivery” cannot be promised from HTTP POST alone.

**Never retry infinitely.** The contract must publish delivery window, max attempts, backoff, timeout threshold, retention limit, manual replay support, and dead-letter visibility. Retries keep the **same eventId and business payload**, while generating a **fresh timestamp/signature for each delivery attempt** if the receiver enforces a short replay window.

## 7. Signing Webhooks with HMAC and Replay Protection

A webhook endpoint is typically exposed to the public Internet. Knowing the URL does not prove a request came from the provider. The sample contract uses:

~~~text
messageToSign = UTF8(timestamp + ".") || rawBodyBytes
signature = Base64(HMAC-SHA256(subscriptionSecret, messageToSign))
header = "sha256=" + signature
~~~

The receiver performs:

1. Identify **subscriptionId** and active secret from trusted configuration—never trust `tenantId` in JSON to pick permissions.
2. Check the timestamp against an acceptance window, e.g., **±5 minutes** with controlled clock skew.
3. Compute HMAC over the **raw request bytes**—never parse JSON and re-serialize before verifying.
4. Compare signatures using a **constant-time** byte comparison.
5. Parse and validate schema/version, ensuring the event belongs to an allowed subscription/event type.
6. Write to an inbox with **unique (subscription_id, event_id)** and enqueue work **in the same transaction**, only then ACKing.

### Spring: Minimal Verifier

~~~java
public final class WebhookSigner {
    private WebhookSigner() {}

    public static boolean verify(
            byte[] body,
            String timestamp,
            String signatureHeader,
            byte[] secret) {

        Instant sentAt;
        try {
            sentAt = Instant.parse(timestamp);
        } catch (DateTimeParseException ex) {
            return false;
        }

        if (Math.abs(Duration.between(sentAt, Instant.now())
                .getSeconds()) > 300) {
            return false;
        }

        if (signatureHeader == null
                || !signatureHeader.startsWith("sha256=")) {
            return false;
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            mac.update((timestamp + ".").getBytes(StandardCharsets.UTF_8));
            byte[] expected = mac.doFinal(body);
            byte[] supplied = Base64.getDecoder()
                .decode(signatureHeader.substring("sha256=".length()));
            return MessageDigest.isEqual(expected, supplied);
        } catch (GeneralSecurityException
                 | IllegalArgumentException ex) {
            return false;
        }
    }
}
~~~

This snippet requires importing **Instant**, **Duration**, **DateTimeParseException**, **Mac**, **SecretKeySpec**, **Base64**, **StandardCharsets**, **MessageDigest**, and **GeneralSecurityException**. The code only verifies signature and timestamp; it **does not yet check eventId replay, subscription authorization, or inbox transactions**. Those steps are mandatory in the processing layer.

**HMAC does not replace TLS** and does not prevent replays on its own. A valid request replayed within the time window still passes signature verification; a unique inbox prevents duplicate side effects. Define a key-rotation policy (key IDs, short grace period for old keys), cap body size before verification, and store secrets in a secret manager.

### Spring: Receiver ACKs After Durable Persistence

After verifying HMAC, the controller parses JSON into **OperationEvent**, checks eventType/tenant/subscription, and runs a transaction writing to **inbox with unique (subscriptionId, eventId)** alongside an internal outbox/queue. Return **204** after commit; if `eventId` was already recorded, ACK without **running side effects a second time**. If persistence fails, return an error so the sender retries.

HMAC secrets must be rotated, access-controlled, and stored in a secret manager. TLS, body size limits, and subscription authorization remain mandatory: a valid signature does not replace authorization checks.

## 8. Sender: Emit Events Only After the Operation Commits

A safe implementation for the origin API:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Spring API
    participant DB as DB + Outbox
    participant W as Worker
    participant D as Webhook delivery
    participant R as Receiver
    C->>API: POST /reports
    API->>DB: Create operation PENDING
    API-->>C: 202 + Location /operations/op-729
    W->>DB: Claim operation + process
    W->>DB: Transaction: SUCCEEDED + result + outbox event
    D->>DB: Read committed outbox event
    D->>R: POST eventId evt-9472 + HMAC
    R-->>D: 204 after inbox persist
    Note over C,API: GET operation remains source of truth
~~~

If the worker only **updates status in the DB** and sends the webhook directly, a crash between commit and send leaves the operation finished with no notification. **Transactional outbox** persists **state transition + outgoing event** in the same transaction. Delivery workers retry from the outbox; receivers stay idempotent since events can still arrive multiple times.

**SUCCEEDED** must mean the core result is ready per contract. Never emit `operation.finished` when merely queuing a downstream step and the business work is not yet complete.

For an operation already in a terminal state, worker retries must not create distinct **logical completion events**. Enforce a unique constraint on `operationId + eventType + terminalVersion` while keeping `eventId` constant across delivery attempts.

## 9. SSE: Client Opens GET and Receives Events from Server

SSE uses HTTP **GET** with a **200 OK** response and media type **text/event-stream**. Unlike webhooks, the client opens the connection to the API and reads one-way events.

~~~http
GET /api/v1/operations/op-729/events HTTP/1.1
Host: api.example.com
Accept: text/event-stream
Authorization: Bearer <access-token>
~~~

The server holds the connection open and sends frames separated by **blank lines**:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

: connected

id: op-729:4
event: operation.finished
data: {"eventId":"evt-9472","operationId":"op-729","sequence":4,"status":"SUCCEEDED","operationUrl":"/api/v1/operations/op-729"}

~~~

Meaning of the lines:

- **id:** event cursor in the stream; browsers send it back via **Last-Event-ID** upon reconnect.
- **event:** event type name, e.g., **operation.finished**.
- **data:** UTF-8 payload; can be a serialized JSON object.
- **retry:** may appear as **retry: 5000** suggesting a reconnect delay (milliseconds) for EventSource; not a promise events are kept forever.
- Lines starting with **:** are comments/heartbeats and do not fire application events.
- **A blank line** terminates an event frame.

SSE does not let clients send business commands back upstream over the same stream. To cancel an operation, the client still calls a dedicated HTTP endpoint such as POST to a cancel action or resource if supported by the API.

### EventSource Client

~~~javascript
const operationId = "op-729";
const stream = new EventSource(
  "/api/v1/operations/" + operationId + "/events",
  { withCredentials: true }
);

stream.addEventListener("operation.finished", async (message) => {
  const event = JSON.parse(message.data);
  // Event is a signal: fetch true state and update UI.
  await refreshOperationFromApi(event.operationId);
  stream.close();
});

stream.onerror = () => {
  // EventSource usually attempts to reconnect.
  // UI also needs polling/fallback if the stream is unusable.
};
~~~

**Browser EventSource limitation:** the standard API does not allow setting arbitrary **Authorization: Bearer ...** headers. Browsers can use session cookies with proper **SameSite/Secure/HttpOnly**, origin, and CORS settings, or use a fetch-based SSE client supporting headers if a token architecture requires it. **Never put access tokens in the query string** to work around this limit, as URLs easily leak into logs, browser history, and telemetry.

## 10. Spring MVC: SSE with SseEmitter

An illustrative controller:

~~~java
@RestController
@RequestMapping("/api/v1/operations")
public class OperationStreamController {

    private final OperationAccess access;
    private final DurableEventStream streamService;

    // Constructor injection omitted.

    @GetMapping(value = "/{id}/events",
                produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public ResponseEntity<SseEmitter> subscribe(
            @PathVariable String id,
            @RequestHeader(value = "Last-Event-ID",
                           required = false) String lastEventId,
            Authentication principal) {

        access.requireReadPermission(principal, id);

        SseEmitter emitter = new SseEmitter(15 * 60 * 1000L);
        streamService.subscribeAndReplay(id, lastEventId, emitter);

        emitter.onCompletion(
            () -> streamService.unsubscribe(id, emitter));
        emitter.onTimeout(() -> {
            streamService.unsubscribe(id, emitter);
            emitter.complete();
        });
        emitter.onError(error ->
            streamService.unsubscribe(id, emitter));

        return ResponseEntity.ok()
            .contentType(MediaType.TEXT_EVENT_STREAM)
            .cacheControl(CacheControl.noCache())
            .body(emitter);
    }
}
~~~

The service pushes an event using:

~~~java
emitter.send(SseEmitter.event()
    .id("op-729:4")
    .name("operation.finished")
    .data(eventPayload, MediaType.APPLICATION_JSON));
~~~

This is a **wiring sketch**, not a full implementation of **DurableEventStream**. To avoid losing events in the gap between replay and live subscription, the service needs **backlog read + live subscription** with clean sequence boundaries. An **SseEmitter registry stored in a single pod's memory** loses connections/events on pod restart and cannot automatically receive events produced by workers on other pods. Multi-instance systems need a durable event log/outbox paired with a message broker/bus, or internal sequence-based polling.

Manage **timeouts, completion, errors, close/disconnect, and emitter cleanup** to prevent memory leaks. Bound concurrent open connections, event rates, and per-tenant limits. Periodic heartbeat comments reduce idle proxy disconnects, though they will not bypass hard maximum connection timeouts on load balancers.

## 11. Last-Event-ID and Recovery After Disconnection

SSE over a network does not guarantee the client always receives the completion event. Example:

~~~text
T1: Client connects, receives id op-729:2.
T2: Network drops.
T3: Worker finishes operation, emits event sequence=4.
T4: Client reconnects, sending Last-Event-ID: op-729:2.
T5: Server replays sequence > 2 still within retention.
~~~

The reconnect request looks like:

~~~http
GET /api/v1/operations/op-729/events HTTP/1.1
Accept: text/event-stream
Last-Event-ID: op-729:2
~~~

**Last-Event-ID is a repositioning hint, not an automatic replay guarantee.** The server needs a **durable event store**, explicit ordering/cursors, and sufficient retention. Keeping events only in memory leaves nothing to replay after restarts.

A practical contract should specify:

1. The cursor is an **operation-scoped sequence**, never relying solely on client timestamps for ordering.
2. Accept only cursors valid for the current operation/tenant; never let cursors read another operation's events.
3. Replay events after the cursor, then transition seamlessly to live events **without gaps**.
4. Replayed events may duplicate earlier ones; clients deduplicate idempotently by eventId/sequence.
5. When a cursor is **expired or outside retention**, the server signals it per contract (e.g., 409 error or reset message), and the client **GETs the operation** to recover final state.
6. Upon receiving **operation.finished** and disconnecting, the client can close the stream and read canonical state; there is no need to hold SSE open forever.

**Never claim exactly-once delivery.** Even with replay, clients can receive duplicate events if the connection drops since SSE has no per-event ACK. The right model is **at-least-once within the supported replay window + idempotent handling + GET fallback**.

## 12. SSE Security and Operation Read Permissions

SSE connections can stay open long-term, yet **permissions must never be checked only once and assumed permanent**.

- Verify the caller has read permission on the operation when **opening the stream**; re-authenticate on every reconnect.
- If a session or permission is revoked while a stream is open, enforce a policy to close or revalidate within a reasonable interval.
- Never allow users to guess an operation ID and subscribe to another tenant's results.
- With cookie authentication, configure **SameSite, Secure, a CORS allowlist**, and cross-origin credential policies; never use wildcard CORS on sensitive streams.
- Cap concurrent open streams per account/IP and total memory/file descriptors; unbounded streams invite DoS.

**SSE still uses HTTP GET** and must never perform business writes. Clients wanting to confirm, cancel, or mutate jobs must call dedicated methods/resources with proper authorization and preconditions.

## 13. OpenAPI: Three Distinct Contracts

OpenAPI describes **202 job acceptance**, **GET operation status**, and **200 text/event-stream**. Outbound webhooks can be documented via **webhooks** in OpenAPI 3.1 or a separate delivery contract.

~~~yaml
openapi: 3.1.0
info: { title: Async Reports API, version: 1.0.0 }
paths:
  /api/v1/reports:
    post:
      summary: Request asynchronous report generation
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema: { type: string }
      responses:
        '202':
          description: Job accepted, completion not promised
          headers:
            Location:
              schema: { type: string, format: uri-reference }
          content:
            application/json:
              schema:
                type: object
                required: [operationId, status, statusUrl]
                properties:
                  operationId: { type: string }
                  status: { type: string }
                  statusUrl: { type: string, format: uri-reference }
  /api/v1/operations/{id}:
    get:
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string }
      responses:
        '200':
          description: Authoritative status source
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Operation' }
  /api/v1/operations/{id}/events:
    get:
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string }
        - in: header
          name: Last-Event-ID
          schema: { type: string }
      responses:
        '200':
          description: SSE emitting operation.finished events
          content:
            text/event-stream:
              schema: { type: string }
components:
  schemas:
    Operation:
      type: object
      required: [id, status]
      properties:
        id: { type: string }
        status:
          type: string
          enum: [PENDING, RUNNING, SUCCEEDED, FAILED, CANCELLED]
        result:
          type: object
          properties:
            href: { type: string, format: uri-reference }
~~~

Real implementations add request bodies, security schemes, 400/401/403/404 errors, webhook/event schemas, retention, and replay rules. Status and event names must match between docs and code.

## 14. Testing HTTP, Redelivery, and Recovery

### 14.1. HTTP Test for Acceptance

~~~java
@Test
void returnsAcceptedWithOperationLocation() throws Exception {
    mockMvc.perform(post("/api/v1/reports")
            .header("Idempotency-Key", "report-intent-729")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"reportType":"SALES",
                 "from":"2026-11-01","to":"2026-11-17"}
                """))
        .andExpect(status().isAccepted())
        .andExpect(header().string("Location",
                                   startsWith("/api/v1/operations/")))
        .andExpect(jsonPath("$.status").value("PENDING"))
        .andExpect(jsonPath("$.operationId").isNotEmpty());
}
~~~

This test assumes the controller creating operations is wired and the caller is authorized. **MockMvc does not prove the worker finished processing**; write integration tests running jobs through queues/workers and calling GET operation to assert status.

### Integration Test Matrix

| Scenario | Evidence |
| --- | --- |
| Worker reruns same job | Single terminal transition and single logical event in outbox |
| Receiver commits but webhook ACK lost | Sender retries; inbox applies eventId only once |
| Invalid HMAC / expired timestamp | Rejected before writing to inbox |
| Webhook 429/5xx | Proper backoff, Retry-After, and dead-lettering |
| Internal callback URL or dangerous redirect | Blocked by SSRF policy |
| Authorized SSE connection | 200 text/event-stream, valid id/event/data and blank line framing |
| SSE drops then reconnects | Last-Event-ID replays from durable store without losing events |
| Expired cursor | Client falls back to GET operation to recover |
| Another tenant or revoked access | Cannot read or receive unauthorized events |
| Proxy timeout, many connections | Heartbeats, cleanup, and connection limits |
| Missed notification | GET operation still provides final state |

Integration tests need real databases/queues and streaming HTTP clients: **MockMvc 202 does not prove** webhook delivery, atomic outbox writes, or SSE replay. Run two workers against one operation and inject commit-then-lost-ACK faults to verify deduplication.

## 15. Exercise: Report Exports with Multi-Channel Notifications

An admin system allows exporting sales reports per tenant. Generation takes 30 seconds to 5 minutes. Users monitor on the web via SSE; partner systems receive webhooks upon completion. Results are exposed at **/api/v1/reports/{reportId}**; only authorized users may download them.

Design an API meeting these requirements:

1. **POST /reports:** return 202 + operation Location, with Idempotency-Key so timeout retries do not spawn duplicate jobs.
2. **GET /operations/{id}:** PENDING/RUNNING/SUCCEEDED/FAILED states, metadata, safe result/error fields, retention.
3. **Webhook subscription:** register and verify HTTPS callbacks, manage secrets, check tenants, prevent SSRF.
4. **Webhook event:** define eventId, operationId, status, schemaVersion, occurredAt; HMAC sign raw body + timestamp, 2xx ACK, retry/backoff/dead-letter, and receiver inbox dedup.
5. **SSE:** GET /operations/{id}/events with id/event/data frames, Last-Event-ID, replay window, and browser network-drop handling.
6. **Security:** authentication, operation/report permissions, CORS/cookies or bearer tokens as appropriate, no URL tokens, connection caps.
7. **Java/Spring:** acceptance controller, worker/outbox, webhook receiver, and SseEmitter or equivalent streaming tech.
8. **Testing:** at least 10 tests covering 202, terminal transitions, lost ACKs, spoofed webhooks, duplicate events, tenant isolation, SSE reconnect, expired cursors, proxy timeouts, and GET fallback.
9. **ADR:** explain when to use webhooks, SSE, or both; define notification latency targets and delivery guarantee limits.

**Passing criteria:** no duplicate reports on retry; terminal operation is the source of truth; no events lost in the commit–publish window; duplicate deliveries cause no duplicate side effects; disconnects never prevent clients from learning the outcome; no cross-tenant data leaks.

## 16. Conclusion

**Webhooks and SSE solve notification delivery; they do not replace the asynchronous operation's source of truth.** A reliable contract starts with **202 Accepted + an operation resource**, then emits events with **stable IDs, clear states, and proper access control**.

**Webhooks** fit server-to-server integration yet require signature verification, bounded retries, inboxes, and SSRF protection. **SSE** fits open UIs yet requires connection caps, access checks, Last-Event-ID, replay, and polling fallbacks. In both cases, accept that events may be redelivered or missed within published retention limits, and design **idempotent handling plus GET reconciliation**.

The most important design question is: **“If a job finishes while every notification channel fails, does the client still have a way to determine the exact outcome without rerunning the work?”**
