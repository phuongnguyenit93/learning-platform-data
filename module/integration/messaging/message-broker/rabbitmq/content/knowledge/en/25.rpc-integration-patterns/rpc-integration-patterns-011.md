# Choosing asynchronous integration vs. synchronous calls by user experience

## 1. Goal and design problem

In the **RPC and integration patterns** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, we studied sending and receiving messages through exchanges, queues, bindings, and routing; implementing Java or Spring AMQP; and handling publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations. Now, a question more important than "how to send messages" is: **what must the user see before a request is considered complete?**

A shopper clicking **Pay** typically needs immediate confirmation of whether the transaction was accepted. By contrast, a user clicking **Export 10-million-row report** does not need to keep an HTTP connection open for minutes: they need assurance that the request was durably recorded, then to be able to close the tab, return to check progress, and download the file later.

After this lesson, you can:

1. Separate **synchrony at the user-experience boundary** from **transport synchrony/asynchrony**.
2. Choose among **direct HTTP/gRPC request–response**, **RabbitMQ RPC (request–reply)**, and **asynchronous RabbitMQ commands/events** based on wait time, reliability, and required interaction.
3. Design `200/201` APIs when already finished and `202 Accepted` when accepted for background work, paired with a job/status resource (`job/status resource`).
4. Define `latency budget`, deadlines, timeouts, retries, and policies when the caller gets an uncertain outcome.
5. Propose `transactional outbox`, `idempotency key`, correlation ID, consumer ACK, and publisher confirm designs for async flows.
6. Recognize when **RPC over RabbitMQ is still synchronous waiting** and why `reply-to`/`correlationId` do not guarantee "exactly once."
7. Build UX with progress tracking, polling, SSE/WebSocket/push notifications, retries/cancellations, and clear error reporting.
8. Measure integration decisions via UX metrics, queue lag, p95/p99 latency, and business completion rates.

**Core message:** Never choose "async" merely because RabbitMQ is in use. Choose the **user-facing state contract** first, then select the integration style that fulfills that contract.

## 2. Two axes to separate: user experience and transport

A system can use RabbitMQ while HTTP still **waits synchronously** to return the result. Conversely, an HTTP API returning `202` immediately and processing backend work via a queue is **asynchronous to the user**.

| Axis | Question | Options |
| --- | --- | --- |
| **User-facing experience** | Must the HTTP/client call wait for the **final business result** right now? | Synchronous: return result; asynchronous: return tracking ID and finish later |
| **Internal communication** | How do services exchange messages? | Direct HTTP/gRPC; RabbitMQ RPC; RabbitMQ commands/events; DB/outbox |
| **Confirmation point** | Up to what milestone is "success" confirmed? | Accepted; durably persisted; broker received; worker completed; DB committed |
| **UI updates** | Where does the user learn the final state? | Direct response; polling; SSE/WebSocket; push/email; status page |
| **Reliability** | On timeout/crash, who resumes and can work duplicate? | Retries/idempotency/outbox/DLQ/deadlines/compensation |

### 2.1. Three familiar patterns

```text
A. Direct synchronous
Browser --HTTP--> API --HTTP/gRPC--> Downstream
Browser <-- 200/201 + result ----------|

B. Synchronous via RabbitMQ RPC
Browser --HTTP--> API --AMQP request--> Queue --> RPC worker
Browser <-- HTTP 200 <-- AMQP reply -----------|
                    (HTTP is still waiting)

C. Asynchronous to the user
Browser --POST--> API --commit job + outbox--> DB
Browser <--202 + jobId + statusUrl-----------|
                        |
                  Outbox dispatcher
                        |
                   RabbitMQ Queue --> Worker --> DB/job status
Browser --GET status / SSE / WebSocket-------------------> sees result
```

**A** is usually simpler and easier to reason about when the backend responds quickly and reliably. **B** can fit when the ecosystem already uses AMQP and needs request–reply, yet putting a broker in between **does not shorten user wait times**; it can even add latency. **C** requires status management and result-delivery design, but suits long, variable tasks or work that must continue after the user leaves the page.

### 2.2. "Accepted" differs from "succeeded"

If HTTP returns:

```http
HTTP/1.1 202 Accepted
Location: /api/jobs/job-123
Retry-After: 3
Content-Type: application/json

{
  "jobId": "job-123",
  "status": "QUEUED",
  "statusUrl": "/api/jobs/job-123",
  "message": "Request has been recorded and is queued for processing"
}
```

the semantics mean **the request was accepted for later processing**, not that the final outcome is guaranteed to succeed. HTTP `202 Accepted` is **non-committal**: downstream execution may still fail or be rejected later. The API should provide a **status monitor** so clients can retrieve outcomes.

Conversely, if the API genuinely finished creating a resource, `201 Created` (with an appropriate `Location`) can be more accurate. Never blindly return `202` when the business work is already complete; that forces unnecessary frontend polling.

## 3. Start by asking: what decision must the user make right now?

Instead of asking "Is RabbitMQ fast or slow?", ask:

1. **What action is the user taking?** Opening a screen, checking a price, submitting a form, placing an order, requesting computation, uploading data, updating account settings?
2. **What information is strictly required immediately to continue?** For instance, login authentication results differ from a welcome email sent afterward.
3. **Can the user safely leave the page?** If yes, an async job is a strong candidate.
4. **What latency is acceptable?** Define SLOs from real user metrics and business needs rather than one blanket threshold for every API.
5. **Does the final outcome involve money, stock, or access rights?** If so, separate `accepted` from `confirmed`/`settled`.
6. **Does the task depend on slow or unstable downstreams?** Avoid holding HTTP requests open indefinitely waiting on them.
7. **Must work survive if the user loses connectivity or closes the app?** A `jobId` and durable state make resumption possible.

### 3.1. Product examples

| User action | UI expectation | Good initial integration | Response |
| --- | --- | --- | --- |
| Verify password/OTP | Immediate pass/fail to proceed | Synchronous to auth service with short deadline | `200`/`401`/`429` per result |
| Read current balance | Fresh enough data for next decision | Sync HTTP/gRPC to source-of-truth or cache with explicit contract | `200` with balance/as-of timestamp |
| Simple order creation | Receive order ID / confirmation of acceptance | Hybrid: sync commit order + outbox, async fulfillment | `201` with `orderId` and `PENDING` status |
| Direct payment | Clear transaction state, never fake success | Sync with deadline to PSP, or async `PROCESSING` if PSP settles asynchronously | `200` only after final confirmation; `202` while pending |
| Send confirmation email | No need to block registration on SMTP | Async event over RabbitMQ | Registration response after business DB commit |
| Large PDF/report export | Work elsewhere, come back to download | Async job + status URL + completion notification | `202` + `jobId` |
| Third-party CRM sync | Never block UI on slow partner APIs | Outbox + queue + retry/backoff | `202` or `SYNC_PENDING` state |
| Shipping fee quote at checkout | Need price before order confirmation | Synchronous with deadline; policy-defined cache/fallback | Fee or explicit "quote unavailable" state |
| Batch CSV import (100k rows) | Progress, per-row errors, cancellable | Async job + progress/error report | `202` + status monitor |
| Content search | Immediate results to browse/act on | Sync query; async index updates | `200` query; eventual consistency may be surfaced |

These are **UX-driven suggestions**, not rigid rules. Even a "Pay" button may need to be async if the PSP settles via callbacks/webhooks; in that case, the UI must display **"Processing"**, never **"Paid"** before final proof.

## 4. Decision matrix: synchronous / asynchronous / hybrid

| Criterion | Direct sync HTTP/gRPC | RabbitMQ RPC waiting for reply | RabbitMQ async job/event | Hybrid: sync commit + async processing |
| --- | --- | --- | --- | --- |
| User needs immediate result | Ideal when latency is stable | Possible, though still blocks | No final result in initial POST | Returns initial resource immediately; secondary work finishes later |
| Work lasts many seconds/minutes | Prone to timeouts and tied-up connections | Holds pending request; reply may arrive late | Well suited | Well suited |
| Needs queuing/backpressure | Must build or enforce upstream | Queued, yet caller still waits | Native fit | Strong, provided durable persistence |
| Final result in HTTP response | Yes | Yes when reply arrives in time | No | Only for the synchronously committed portion |
| Client closes page | Request may cancel; downstream work may still run | RPC may still execute; reply can be lost | Job continues if durably stored | Async portion continues |
| Retries after network loss | Requires idempotency | Requires idempotency, correlation, and timeouts | Requires idempotency/ACK/DLQ | Requires idempotency/outbox |
| Observability & ops | Request traces, SLOs | Request + reply correlation, queue lag | Job state, DLQ, retries, polling | Resource state + outbox |
| API/UI complexity | Low | Moderate; grows with RPC lifecycle | Higher: job status, notifications, retention | Moderate/high |
| When downstream is down | Can fail fast / circuit-break | Can queue requests, yet reply times out | Buffers backlog if broker/consumers sized properly | Accepts requests while DB is healthy |
| Temporal coupling | Client bears downstream latency | Client still bears queue+process+reply duration | User decoupled from execution duration | Waits only for durable acceptance |

### 4.1. Decision tree

```mermaid
flowchart TD
    A["Does the user need the final business result immediately in the response?"] --> B{"Can deadline/SLO be met under real load?"}
    B -- "Yes" --> C{"Does a suitable direct synchronous API exist?"}
    C -- "Yes" --> D["Sync HTTP/gRPC + timeout + circuit breaker"]
    C -- "No, AMQP RPC available" --> E["RabbitMQ request/reply with timeout, idempotency"]
    B -- "No" --> F["Do not hold the request; choose async or redesign UX"]
    A -->|No| G{"Need immediate confirmation of resource creation/request intake?"}
    G -- "Yes" --> H["Hybrid: DB commit + outbox, return 201/202 appropriately"]
    G -- "No" --> I["Async command/event; add job status if user-facing"]
    F --> H
```

Sometimes the best solution combines patterns. For example, **creating an order** synchronously to issue an `orderId`, **scheduling delivery** asynchronously, and **checking order status** synchronously from a read model.

## 5. Choose by latency budget, not gut feeling

### 5.1. Budget deadlines from the user backward

Suppose a price lookup must respond within 800 ms at p95 (an illustrative assumption). The budget must cover:

```text
Browser/network              80 ms
Gateway + authentication    100 ms
API application              70 ms
Downstream + connection     350 ms
Serialization/network       100 ms
Headroom                    100 ms
-----------------------------------
Hypothetical total          800 ms
```

If the downstream frequently exceeds that budget at p95/p99, inserting a queue while still waiting for the reply **will not magically speed it up**. A queue also adds **queue wait time** driven by backlog and worker throughput.

Options include transparent caching/fallbacks, load shedding, cutting synchronous hops, or moving the journey to an **async job** if the product permits delayed results.

### 5.2. Aligned deadlines across layers

A common bug:

```text
Browser timeout = 2 s
API -> RPC timeout = 10 s
Worker -> DB timeout = 30 s
```

The browser already gave up after 2 seconds, while the API and worker keep consuming resources for many more seconds. For synchronous flows, propagate an **overall deadline** (or remaining budget) across hops whenever possible, alongside connection, request, and DB timeouts. Never stack sequential retries that push total time past the SLO.

| Timeout type | Contract |
| --- | --- |
| HTTP client timeout | Client stops waiting for the response; **uncertain** whether server stopped processing |
| Gateway timeout | No timely downstream response; side-effect state may be unknown |
| `RabbitTemplate.replyTimeout` | No RPC reply arrived before deadline; **does not** prove worker never ran |
| Publisher confirm timeout | Unknown whether the broker accepted the publish |
| DB timeout | DB operation timed out; transaction outcome must be verified per DB rules |
| Job execution deadline | Job can transition to `TIMED_OUT`/`FAILED` or request cancellation per policy |
| Message TTL | Retention limit for queued messages; **does not** cancel active processing |

### 5.3. UX metrics to align on

- **Time to acknowledgement:** from button click until the user sees the request **was saved/accepted**.
- **Time to useful result:** time until enough data arrives to proceed.
- **Time to final completion:** total duration until the job completes.
- **p50/p95/p99 latency:** tail latency often dictates perceived quality under peak load.
- **Completion success rate:** percentage of requests reaching a successful terminal state within SLA.
- **Pending age/queue lag:** work accepted but not yet started or finished.
- **Abandonment/retry rate:** users leaving or repeatedly re-clicking because status is unclear.

Do not optimize `POST` down to 50 ms while letting 30% of jobs stall for 30 minutes unseen. End-to-end UX requires tracking both **acceptance** time and **completion** time.

## 6. Direct synchronous calls: when is HTTP/gRPC better than RabbitMQ?

### 6.1. Advantages

- Intuitive request/response: HTTP status, error codes, and payload return in one call.
- Easy propagation of deadlines, auth context, tracing, and per-request circuit breakers.
- Fits short data reads, authentication, and pre-confirmation checks.
- Fewer hops than RabbitMQ RPC when two services can talk directly and downstreams are fast.

### 6.2. Limitations

- API availability depends on every downstream on the synchronous path.
- Slow downstreams tie up request threads/connections, risking cascading load across services.
- A timeout does not mean **the underlying action never happened**. A fund-transfer request timing out after the receiver commits can cause double transfers if the user clicks "retry" without idempotency.
- Deep synchronous chains A→B→C→D compound latency and failure rates.

### 6.3. Synchronous JSON contract example

```http
POST /api/v1/shipping/quote HTTP/1.1
Content-Type: application/json

{"orderId":"O-100","postalCode":"700000"}

HTTP/1.1 200 OK
Content-Type: application/json

{"orderId":"O-100","amount":35000,"currency":"VND"}
```

**Contract:** the response returns the **computed shipping fee**. If the downstream misses the deadline, the API must return a meaningful error (e.g., `503`/`504` depending on fault layer) or a clearly specified fallback. Never silently return an unverified "success" fee.

## 7. RabbitMQ RPC: request–reply is synchronous when the caller waits

### 7.1. RabbitMQ RPC mechanics

RabbitMQ RPC sends a request message to a queue and receives the reply via `reply-to`, matched by `correlationId`. Diagram:

```mermaid
sequenceDiagram
    participant U as UI/HTTP client
    participant A as API (RabbitTemplate)
    participant Q as RabbitMQ rpc queue
    participant W as RPC worker
    U->>A: GET /quote (deadline)
    A->>Q: request + reply-to + correlation ID
    Q->>W: deliver request
    W->>W: compute quote
    W-->>A: reply to reply-to (correlation ID)
    A-->>U: HTTP 200 + result
```

RabbitMQ is an asynchronous transport, yet **API A is still waiting for the reply**. Therefore, this flow is **synchronous to the user** and needs deadlines just like HTTP/gRPC.

### 7.2. Important AMQP fields

| Field | Role | Risk if missing |
| --- | --- | --- |
| `replyTo` | Tells the responder where to send the reply | Client never receives the response |
| `correlationId` | Matches the right reply to the request | Mixing results across concurrent calls |
| `messageId` / `requestId` | Stable ID for business/idempotency | Retries can execute side effects twice |
| `expiration` / request deadline | Bounds how long a request remains useful | Stale requests processed after long backlogs |
| `contentType`/schema version | Guides payload deserialization | Incompatible payloads, unclear failures |
| Minimal `traceId`/`userContext` | Tracing and policy authorization | Hard to debug; risk of leaking unnecessary sensitive data |

`correlationId` does not replace `idempotencyKey`: a retry triggered by the user clicking again may carry a new correlation ID while representing **the same business action**, requiring deduplication by a stable business key.

### 7.3. Direct Reply-To: convenient, not a durable reply

RabbitMQ provides `amq.rabbitmq.reply-to` (Direct Reply-To) to avoid declaring a new reply queue per request. Spring's `RabbitTemplate` prefers Direct Reply-To by default when supported by the broker.

**Limitation:** Direct Reply-To provides **at-most-once** reply semantics without durable storage on disconnect; reply messages can be dropped. Clients must handle timeouts, retries, and late responses. If durable results are required, store outcomes keyed by `jobId` or use an explicit reply queue per requirements rather than expecting Direct Reply-To to replace a state database.

### 7.4. Spring Boot RPC example (short contract illustration)

Illustrative code using `spring-boot-starter-amqp` and an existing `pricing.rpc` queue with a responder returning JSON strings. `RabbitTemplate` manages reply-to and correlation inside `convertSendAndReceive(...)`.

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PricingRpcConfiguration {

    @Bean("pricingRpcTemplate")
    RabbitTemplate pricingRpcTemplate(
            org.springframework.amqp.rabbit.connection.ConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setReplyTimeout(900); // ms: illustrative only, measure per SLO
        return template;
    }
}
```

Client:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class PricingRpcClient {
    private final RabbitTemplate rpcTemplate;

    public PricingRpcClient(
            @Qualifier("pricingRpcTemplate") RabbitTemplate rpcTemplate) {
        this.rpcTemplate = rpcTemplate;
    }

    public String quoteJson(String requestJson) {
        Object result = rpcTemplate.convertSendAndReceive(
            "", "pricing.rpc", requestJson);

        if (result == null) {
            // Reply timeout: DO NOT conclude the worker did not process it.
            throw new PricingUnavailableException("RPC reply timed out");
        }
        return (String) result;
    }

    static final class PricingUnavailableException
            extends RuntimeException {
        PricingUnavailableException(String message) { super(message); }
    }
}
```

Responder:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PricingRpcResponder {

    @RabbitListener(queues = "pricing.rpc")
    public String calculate(String requestJson) {
        // Demo: replace with JSON parsing, validation, calculation, backend timeouts.
        return "{\"amount\":35000,\"currency\":\"VND\"}";
    }
}
```

**Important facts about this example:**

1. `convertSendAndReceive(...)` **blocks the calling thread** until a reply arrives or `replyTimeout` expires. When called from a synchronous HTTP controller, the HTTP client still waits.
2. `@RabbitListener` return values are sent by the listener adapter as replies using request metadata; production apps need proper converters and schemas.
3. `replyTimeout=900` is an illustrative number, not a universal setting for every workload.
4. If `pricing.rpc` does not exist, requests fail to route; configure/monitor publisher returns/mandatory or topology and surface routing errors clearly instead of lumping everything into "timeout."
5. When using `RabbitTemplate` for RPC, **do not arbitrarily register a custom `ReturnsCallback` on that same template**: Spring AMQP uses returns internally to detect unroutable requests and has callback constraints. Per docs, enabling publisher returns on the connection factory and letting the template manage returns lets `mandatory` detect unroutable requests cleanly.
6. Replies can arrive late after the deadline when the caller has already moved on. Enforce idempotent handling and log correlation; never treat a reply timeout as a rollback.
7. For sensitive payloads, validate content types and authorization, cap payload sizes, and never pass raw user tokens in messages.

### 7.5. When should you avoid RabbitMQ RPC?

- The request needs **ultra-low latency** and two services can talk directly without queuing.
- Workers can exceed HTTP timeouts; request queues grow while callers time out anyway.
- The business action has non-idempotent side effects, making retries after reply timeouts risky.
- You want to track long-running progress after the user closes the tab: use **durable job status** rather than relying on reply-to.
- Services only use RPC to "hide" a long synchronous call chain; temporal and availability coupling remain intact.

## 8. User-facing asynchrony: return accepted work, not fake results

### 8.1. Designing the status resource

For a long-running `export report` task:

```http
POST /api/v1/exports HTTP/1.1
Idempotency-Key: export-user-42-20261128-01
Content-Type: application/json

{"from":"2026-11-01","to":"2026-11-28","format":"CSV"}

HTTP/1.1 202 Accepted
Location: /api/v1/exports/job-1001
Retry-After: 3
Content-Type: application/json

{
  "jobId":"job-1001",
  "status":"QUEUED",
  "statusUrl":"/api/v1/exports/job-1001"
}
```

Frontend follows up:

```http
GET /api/v1/exports/job-1001 HTTP/1.1

HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId":"job-1001",
  "status":"RUNNING",
  "progressPercent":65,
  "startedAt":"2026-11-28T10:00:00+07:00",
  "message":"Exporting data"
}
```

When completed:

```json
{
  "jobId": "job-1001",
  "status": "SUCCEEDED",
  "progressPercent": 100,
  "downloadUrl": "/api/v1/exports/job-1001/file",
  "completedAt": "2026-11-28T10:02:30+07:00"
}
```

If failed:

```json
{
  "jobId": "job-1001",
  "status": "FAILED",
  "errorCode": "SOURCE_UNAVAILABLE",
  "message": "Could not complete because the data source is temporarily unavailable",
  "canRetry": true
}
```

**Never return `SUCCEEDED` in `POST` just because the message entered RabbitMQ.** That confuses **accepted** with **completed**. `GET status` can normally return `200 OK` carrying the job state, even when `FAILED`; HTTP resource retrieval status and job business state are two distinct layers.

### 8.2. Keep the state model transparent

```mermaid
stateDiagram-v2
    [*] --> QUEUED: Valid POST, commit DB + outbox
    QUEUED --> RUNNING: Worker acquires lease / starts
    RUNNING --> SUCCEEDED: Result committed and file ready
    RUNNING --> RETRYING: Transient error
    RETRYING --> QUEUED: Scheduled retry
    RUNNING --> FAILED: Permanent error / retries exhausted
    QUEUED --> CANCELLED: Cancelled before starting
    RUNNING --> CANCELLING: Best-effort cancellation request
    CANCELLING --> CANCELLED: Worker stops safely
    CANCELLING --> SUCCEEDED: Finished before cancellation took effect
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

These states **are not built-in RabbitMQ features**. They belong to the application's database/job service. Queues merely transport messages; job state management requires durable persistence and consistent transition rules.

### 8.3. What should the UI do?

- After `202`, display "Request accepted" and provide the ID/link so the user can return later.
- While `QUEUED`, display "Waiting in queue"; never fake 5% progress when the job has only been enqueued.
- While `RUNNING`, display real progress if measurable; otherwise show "Processing" with the latest update timestamp instead of a meaningless animated progress bar.
- When `SUCCEEDED`, show a view/download button, noting link expiration if applicable.
- When `FAILED`, explain the issue in user-friendly terms with retry/support options rather than dumping stack traces.
- When `TIMED_OUT` or `UNKNOWN`, explain that the system is verifying status, discouraging repeated clicks that trigger duplicate work.
- If the user reloads or switches devices, the job remains accessible per authorization, independent of one browser tab's state.

## 9. Making `202 Accepted` meaningful: persist durably before returning

A dangerous anti-pattern:

```java
@PostMapping("/exports")
public ResponseEntity<?> submit(@RequestBody ExportRequest request) {
    rabbitTemplate.convertAndSend("exports.x", "export.create", request);
    return ResponseEntity.accepted().build(); // No durability guarantee
}
```

If the publish is unconfirmed, the exchange/routing key is wrong, or the app crashes right after returning HTTP, the user gets "accepted" with no trackable job. The minimum safe design for important tasks:

1. Validate the request, check authorization, and enforce quotas/load limits.
2. In **one DB transaction**, insert the `QUEUED` `job` row and an **outbox event**.
3. Commit the transaction successfully before returning `202` with `jobId/statusUrl`.
4. Outbox worker publishes the command to RabbitMQ with publisher confirms + returns if needed.
5. Once the broker confirms valid routing, mark the outbox row sent. If unknown/timed out, retain it for safe retry.
6. Consumer receives, executes idempotently, updates job state, and ACKs only after commit.
7. After repeated failures, route to retry/DLQ and update the job to `FAILED` per policy so the user never waits forever.

### 9.1. Transactional outbox sequence

```mermaid
sequenceDiagram
    participant UI as Browser
    participant API as API + Database
    participant OB as Outbox worker
    participant MQ as RabbitMQ
    participant W as Export worker
    UI->>API: POST /exports + Idempotency-Key
    API->>API: Transaction: insert job QUEUED + outbox
    API-->>UI: 202 + jobId + statusUrl (after commit)
    OB->>MQ: Publish export command + eventId
    MQ-->>OB: Publisher confirm (check return)
    MQ->>W: Deliver export job
    W->>W: Generate file + commit job result
    W->>MQ: Consumer ack after commit
    UI->>API: GET /exports/{jobId}
    API-->>UI: 200 + SUCCEEDED + downloadUrl
```

`202` does not wait for the worker to finish, yet **it waits for the DB commit** so the promise "request recorded" is trustworthy. If **the DB is down**, the API must not return accepted without an alternative durable mechanism.

### 9.2. Spring Boot controller example (contract illustration)

```java
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/exports")
public class ExportController {

    private final ExportJobService jobs;

    public ExportController(ExportJobService jobs) {
        this.jobs = jobs;
    }

    public record ExportRequest(String from, String to, String format) {}
    public record Accepted(String jobId, String status, String statusUrl) {}
    public record Status(String jobId, String state,
                         Integer progressPercent, String downloadUrl) {}

    @PostMapping
    public ResponseEntity<Accepted> create(
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @RequestBody ExportRequest request) {

        // Transactional service: INSERT job + outbox, commit before returning.
        String jobId = jobs.acceptAndCommit(idempotencyKey, request);
        String statusUrl = "/api/v1/exports/" + jobId;

        return ResponseEntity.accepted()
            .location(URI.create(statusUrl))
            .header("Retry-After", "3")
            .body(new Accepted(jobId, "QUEUED", statusUrl));
    }

    @GetMapping("/{jobId}")
    public Status status(@PathVariable String jobId) {
        // Service must verify caller's permission to view this job.
        return jobs.findStatusForCurrentUser(jobId);
    }
}
```

Service contract used in the example:

```java
public interface ExportJobService {

    // Implement with @Transactional on a Spring-managed service:
    // - validate permissions/quotas and payload;
    // - enforce uniqueness on (userId, idempotencyKey);
    // - if key exists with same payload, return same jobId;
    // - if key exists with different payload, return 409 Conflict;
    // - insert job + outbox in ONE transaction;
    // - return only after successful commit.
    String acceptAndCommit(String idempotencyKey,
                           ExportController.ExportRequest request);

    // Enforce authorization; return 404/403 per policy if job does not belong to user.
    ExportController.Status findStatusForCurrentUser(String jobId);
}
```

**This is a contract example, not a complete JPA implementation.** Real systems must build the service/repository, validation, exception mapping, transactions, and security. Never apply side effects in the controller and check idempotency afterward.

### 9.3. Protecting against repeated user clicks

Require an `Idempotency-Key` header on requests:

| Call | Key | Payload | API behavior |
| --- | --- | --- | --- |
| Call 1 | `K-100` | Export November report | Create `job-123`, return `202` |
| Call 2 after network timeout | `K-100` | Same request | Return existing `job-123`, do not create a new job |
| Call 3 | `K-100` | Changed date range | Return `409 Conflict` or equivalent policy error |
| Genuinely new request | `K-101` | Export November report | Create new job if business rules allow |

Keys must be **scoped by user/tenant/operation**, backed by unique constraints, retention policies, and payload fingerprint verification; never trust raw client keys for access control. For high-impact side effects, enforce idempotency transactionally so concurrent requests cannot race past checks and create duplicate jobs.

## 10. Async workers, retries, and user-facing information

### 10.1. Consumer handling the command

A basic listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ExportWorker {

    private final ExportProcessingService service;

    public ExportWorker(ExportProcessingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "exports.jobs")
    public void handle(String jobId) {
        // Transaction-safe, idempotent by jobId:
        // acquire lease if not held by another worker;
        // move QUEUED -> RUNNING; generate file;
        // commit result -> SUCCEEDED before returning/ACKing.
        service.executeIdempotently(jobId);
    }
}

interface ExportProcessingService {
    void executeIdempotently(String jobId);
}
```

With `AcknowledgeMode.AUTO`, the Spring container normally ACKs after the listener completes cleanly. On failure, reject/requeue/retry behavior depends on container and advice settings. A redelivered message after a crash can execute **twice**; workers must inspect job state/leases and prevent uncontrolled duplicate files or side effects.

### 10.2. Separating transient from permanent errors

| Error | Backend handling | Status / UX |
| --- | --- | --- |
| Temporary DB disconnect | Bounded retry with backoff/jitter | `RETRYING` + message "Retrying" |
| Record missing because user deleted it | Intentional failure, no infinite retries | `FAILED` + clear error code |
| Export service timeout | Retry or split job within deadline | `RETRYING`/`FAILED` per policy |
| Poison message / bad schema | NACK/reject per policy → DLQ; alert | `FAILED`, support or fix guidance |
| Broker down during outbox publish | Retain in outbox, retry on recovery | `QUEUED` longer than usual; surface delay notice |
| Worker crashes after commit before ACK | Redelivery; consumer deduplicates by job/event ID | No duplicate output; remains `SUCCEEDED` |
| Job expires (past deadline) | Conditional transactional move to terminal state | `TIMED_OUT` or `FAILED`, retry guidance |
| User requests cancellation | Mark cancel requested; worker checks before side effects | `CANCELLING`; `CANCELLED` only once confirmed |

Do not lump every error into "Network error, please retry." In the UI, users need to distinguish **retryable**, **automatically retrying**, **completed**, and **requires support**.

### 10.3. A DLQ does not automatically mark the job `FAILED`

If a command moves to a dead-letter queue without a consumer or reconciliation process, the DB job can remain stuck in `RUNNING` forever. You need:

- A DLQ monitor/consumer mapping dead-lettered messages back to `jobId` to set terminal failure states per policy.
- A job watchdog detecting `RUNNING` past threshold, expired leases, overdue retries, or missing heartbeats.
- Admin tooling to inspect `eventId`/`correlationId`, perform controlled replays, or mark failed after verification.
- Long enough job-state retention for users to inspect history; never delete job status records at the same time RabbitMQ drops messages.

**A RabbitMQ queue is a work-transport mechanism, not a substitute for a user-facing state database.**

## 11. Delivering updates to the UI: polling, SSE, WebSocket, webhooks

Once HTTP `POST` returns `202`, the user needs progress updates. Several options exist:

| Option | How it works | Best for | Caveats |
| --- | --- | --- | --- |
| **Polling** | Client periodically calls `GET /jobs/{id}` | Most web/mobile apps, simple to implement | Read load; use backoff/jitter and stop on terminal states |
| **SSE** | Server pushes one-way updates over an HTTP stream | Web dashboards needing live status | Connections drop; reconnect and fetch snapshot |
| **WebSocket** | Bidirectional, subscribe to job updates | Rich interactive UIs with continuous feedback | Room/auth/reconnect/sticky-state management |
| **Push notification** | Mobile alert when result is ready | Long jobs when users close the app | Permissions, expired tokens; never use push as source of truth |
| **Email** | Sends completion notification | Long reports or background workflows | Delays/spam filters; download links must expire |
| **Webhook** | Server-to-server callback | B2B partners | Sign payloads, retries, idempotent receivers, replay protection |

### 11.1. Load-bounded polling

A client can:

1. Start polling after receiving `202` and `statusUrl`.
2. Respect `Retry-After` if provided; otherwise use a UX-appropriate cadence.
3. Increase polling intervals with backoff on long jobs, adding jitter to prevent synchronized thundering herds.
4. Stop polling upon reaching `SUCCEEDED`/`FAILED`/`CANCELLED`/`TIMED_OUT`.
5. After network drops and reconnection, fetch the **current snapshot** instead of guessing missed updates.

With tens of thousands of concurrent jobs, polling every 100 ms can be too expensive; consider SSE/WebSocket, status caching, and read-capacity budgeting.

### 11.2. Realtime events must not replace durable state

`SSE`/`WebSocket` are usually **best-effort notification** channels. Users can disconnect and miss a `job.completed` event. Therefore:

- **The DB job state** is the source of truth.
- Reconnects must fetch the current status snapshot.
- Push payloads should contain only IDs/high-level state; sensitive data must require authorization checks via protected APIs.
- If full notification replay is needed, maintain a dedicated event log/sequence rather than assuming WebSockets store history.

## 12. Cancelling and "retrying" jobs is not as simple as cancelling HTTP

### 12.1. Closing a browser tab must not cancel the job

In async workflows, a primary goal is allowing jobs to continue when clients disconnect. Thus **closing a tab should not automatically cancel the job** unless product rules specifically dictate it. Provide an explicit endpoint:

```http
POST /api/v1/exports/job-1001/cancel HTTP/1.1

HTTP/1.1 202 Accepted
Location: /api/v1/exports/job-1001

{"jobId":"job-1001","status":"CANCELLING"}
```

This is a **cancellation request**, not a promise the job has already stopped. Workers must check status before side effects, guard transactions, and transition to `CANCELLED` or `SUCCEEDED` depending on race timing.

### 12.2. How to cancel work already running?

RabbitMQ has no messaging-layer API to "instantly delete an in-flight message and roll back all worker side effects." Cancellation belongs to business logic:

- Persist `cancellationRequested` in the DB.
- Have workers check between steps or inspect a state-backed cancellation token.
- Define which already-committed sub-steps cannot be rolled back.
- For completed side effects, trigger a **compensating action** (e.g., refund) rather than attempting physical rollback.
- Return `CANCELLED` only after policy-compliant confirmation.

### 12.3. Retrying a failed job

A retry endpoint should create a **new attempt** or transition the job through a controlled state change while preserving an audit trail. Never blindly republish an old message with a new key and wipe out `FAILED` history; that obscures logs, risks duplicate side effects, and prevents support from identifying which attempt ran.

## 13. Data consistency across synchronous and asynchronous models

### 13.1. Synchronous does not guarantee exactly-once

An HTTP/gRPC or RabbitMQ RPC call can apply a side effect downstream and **lose the response**. The caller times out and retries; the downstream receives it a second time. For write operations, both sync and async flows need:

- A stable idempotency key or business operation ID.
- Transactions and unique constraints in the authoritative data store.
- A check asking "has this command already been applied?"
- Bounded retry policies with backoff, especially for payment and inventory operations.

### 13.2. Asynchronous usually implies eventual consistency

A command recorded in a job/outbox table does not mean read models update instantaneously. The UI should reflect this cleanly:

```json
{
  "orderId":"O-100",
  "paymentStatus":"PROCESSING",
  "shipmentStatus":"NOT_STARTED",
  "lastUpdatedAt":"2026-11-28T10:01:00+07:00"
}
```

Never display `paymentStatus=PAID` merely because a payment request was submitted before final confirmation. If users need read-your-writes immediately after submitting, return freshly committed fields in the response or query the authoritative source rather than a lagging async read model.

### 13.3. Event ordering

If a user rapidly clicks "Increase quantity" and then "Cancel order," parallel async consumers can process them out of send order if messages land in different queues/partitions or run concurrently. Design with:

- Partitioning/routing keys by the entity requiring order (e.g., `orderId`).
- Entity versions/sequences, optimistic locking, and state transition checks.
- Idempotency for retries and redeliveries.
- Meaningful conflict responses rather than silently corrupting state.

**A queue cannot guess that `CancelOrder` must execute after `IncreaseQuantity`** unless producers, routing, and domain logic enforce that relationship.

## 14. SLOs, backpressure, and admission rejection rules

### 14.1. `202` must not be an unlimited promise

An async system might accept 10,000 jobs/minute while processing only 100 jobs/minute. Unbounded `202` responses grow queues until users wait hours. Enforce admission control:

- Per-user/tenant quotas so one customer cannot starve all workers.
- Caps on total `QUEUED`/`RUNNING` jobs.
- Explicit priority rules by job class to avoid starvation.
- When overloaded, reject with `429 Too Many Requests` or `503 Service Unavailable` plus `Retry-After`, **before accepting/persisting the job**.
- Once committed and `202` is returned, the system is responsible for retaining the job and state per contract; never silently drop it because a queue filled up.

### 14.2. Estimating queue wait time from metrics

A rough estimate (not a replacement for rigorous queueing models):

```text
waiting jobs = 4,000
steady worker throughput = 100 jobs/minute
approx wait time for newest job ~= 40 minutes
```

This estimate only holds if jobs have uniform cost, steady throughput, no priority lanes, and no incoming burst. In reality, monitor queue age, p95 job duration, worker efficiency, redelivered message counts, and arrival vs. completion rates per minute.

Use those metrics to decide whether an **estimated wait time** is trustworthy enough to display, or if the UI should simply say "Waiting in queue."

### 14.3. When to return to synchronous calls

Not every long task belongs in async:

- The user needs the answer to make an immediate decision; returning `202` breaks the workflow.
- The domain lacks job/state persistence or user-update channels, and delayed results lose value.
- Clients cannot poll or receive notifications and have no alternate delivery channel.
- Request volume is low, processing is fast/stable, and job-state overhead outweighs benefits.

In those cases, optimize the sync API, set deadlines and circuit breakers, and define clear fallback behavior if results miss the deadline.

## 15. Security, authorization, and user contracts

An async API introduces a new status resource into your surface area. Never treat `jobId` as the sole secret protecting job access.

- Both `POST` and `GET /jobs/{id}` must enforce authentication/authorization, tenant isolation, and permission to view outputs.
- `Idempotency-Key` must be scoped; never let one user probe another user's key to obtain their `jobId`.
- File download links may need short-lived signed URLs, access checks, and retention policies.
- Correlation IDs are for tracing; never embed raw credentials/tokens in message headers.
- For personal data, enforce retention limits on messages, status payloads, logs, and DLQs; encrypt in transit (TLS) and at rest as required.
- SSE/WebSocket/status subscriptions must authenticate both at connection handshake and per-job subscription.
- Webhooks must sign requests, prevent replay, and support safe retries on receivers.
- Client-facing error states must never leak internal stack traces, queue names, hostnames, or SQL details.

## 16. Monitoring and troubleshooting across both integration styles

### 16.1. Common observability

| Metric/log | Synchronous | Asynchronous | Meaning |
| --- | --- | --- | --- |
| API p50/p95/p99 | Critical | Critical for **acceptance latency** | UX latency |
| Downstream timeout rate | Critical | Track publisher/worker timeouts separately | Detect cascades |
| Queue ready/unacked/lag | When using RabbitMQ RPC | Critical | Backpressure, consumer issues |
| Jobs accepted/completed/failed | May map to action state | Mandatory when jobs exist | End-to-end business outcomes |
| Oldest pending age | Not typical for pure sync APIs | Critical | Stuck jobs |
| Publisher confirms/returns | When using broker | Critical | Broker confirmation and routing |
| DLQ depth/retry attempts | When using broker | Critical | Poison messages |
| Duplicate requests skipped | For write operations | Critical | Prevents repeated clicks/redeliveries |
| Callback/push delivery failures | N/A | For SSE/WebSocket/webhooks | UI update reliability |
| Cancellation success rate | Depends on API | Useful for long jobs | UX and resource savings |

### 16.2. Common troubleshooting matrix

| Symptom | Likely explanation | Action |
| --- | --- | --- |
| User sees spinner then 504, yet backend mutated data | Caller timed out while downstream committed | Deduplicate by operation ID; let users look up final status |
| RPC times out despite messages in queue | Slow workers, backlog, or lost reply | Measure queue age, reply-to/correlation; enforce deadlines, safe retries |
| Repeated form clicks create multiple jobs | Missing idempotency | Enforce unique key + payload fingerprint in transaction |
| API returns `202` with no status URL | UX lacks tracking mechanism | Add job resource and `Location` header |
| Job stays `RUNNING` forever | Worker crashed, missing heartbeat/lease, or DLQ did not update state | Watchdog, lease expiry, reconciliation |
| UI shows "Succeeded" before worker runs | Confused broker confirm with business completion | Separate `ACCEPTED/QUEUED` from `SUCCEEDED` |
| Completion email arrives before status API updates | Inconsistent ordering across push channels and DB updates | Commit state before notifying; client fetches authoritative state |
| User clicked Cancel yet still received result | Race between cancellation and completion | Define best-effort cancel, show actual final state |
| Queue drains slower hour by hour | Intake exceeds service capacity | Admission limits, capacity planning, worker scaling |
| Async job "vanished" after app crash | Published directly before `202` without durable accept | Commit DB + outbox before acknowledging |
| Push notification lost while offline | Push is not durable storage | Reconnect + `GET` status |
| Event processed twice | Redelivery or retry after uncertain publish | Idempotent consumers and DB unique constraints |

## 17. Design labs for hands-on practice

### 17.1. Lab A: building request–reply with a deadline

**Goal:** experience user-facing synchrony even over AMQP transport.

1. Declare queue `pricing.rpc` and a `@RabbitListener` responder returning prices.
2. Use `RabbitTemplate.convertSendAndReceive` with a short reply timeout.
3. Send 100 requests and measure end-to-end p50/p95 from the HTTP client.
4. Add `Thread.sleep` in the responder to simulate processing slower than the deadline.
5. Observe caller timeout while the worker still finishes and the reply arrives late.
6. If the RPC has side effects, add a stable `requestId` and idempotency for caller retries.

**Passing criterion:** explain why request–reply over RabbitMQ remains **synchronous to the user**.

### 17.2. Lab B: async export with HTTP `202`

**Goal:** return reliable acceptance and track progress.

1. Create DB tables `export_jobs` and `outbox_events`.
2. `POST /api/v1/exports` checks `Idempotency-Key` and commits job + outbox in one transaction.
3. Return `202` and `Location: /api/v1/exports/{id}` only after commit.
4. Outbox worker publishes `jobId` to RabbitMQ and monitors publisher confirms/returns.
5. Consumer generates the file, updates `RUNNING` and `SUCCEEDED`, and ACKs after commit.
6. Client polls status until terminal state; adding SSE/WebSocket is an extension.
7. Simulate a crash between DB commit and publish; verify the job stays in the outbox for dispatch.
8. Simulate a crash between worker commit and consumer ACK; verify no duplicate output files are produced unnecessarily.

**Passing criterion:** no job given `202` disappears due to process restarts, and users can always query status by ID.

### 17.3. Lab C: UI decisions for a payment flow

Design two options:

- **Option 1 (sync):** HTTP waits for the PSP's final status within a deadline. If confirmed, return `PAID`; on timeout, display `UNKNOWN/PROCESSING` and use the idempotency key to query status.
- **Option 2 (async/hybrid):** Persist a durable payment intent, return `202 PROCESSING`, let workers/PSP webhooks update final state, UI polls/receives push, and never ship before `PAID`.

Evaluate p95 latency, double-charge risk, late PSP callbacks, user abandonment, and fulfillment SLAs. **Never** mark payment successful simply because the command entered RabbitMQ.

### 17.4. Comprehensive test matrix

| Test | Action | Expected result |
| --- | --- | --- |
| T1 | RPC responder replies fast | Caller gets result within deadline |
| T2 | RPC responder slower than reply timeout | Caller handles timeout; downstream state still verified |
| T3 | Late RPC reply after retry | No duplicate side effects applied |
| T4 | Async POST succeeds | `202` + `jobId` + `statusUrl`, DB committed |
| T5 | DB commit fails on async POST | No fake accepted; API returns proper error |
| T6 | User clicks Submit twice with same key | Only one job, same `jobId` |
| T7 | Same key reused with different payload | Conflict, never reuses wrong job |
| T8 | Broker disconnects during outbox send | Job stays pending; retry produces no duplicate side effects |
| T9 | Worker crashes after DB commit before ACK | Message may redeliver; job still yields one outcome |
| T10 | DLQ receives poison message | Job updates error state/watchdog; never stuck `RUNNING` |
| T11 | Client closes tab and reopens | Job status still queryable |
| T12 | SSE/WebSocket drops connection | Reconnects and fetches snapshot |
| T13 | User cancels job while `RUNNING` | Transitions `CANCELLING` then `CANCELLED` or `SUCCEEDED` per race |
| T14 | System overloaded | Rejects with `429/503` or queues within clear SLA |
| T15 | One of two subscriber queues loses its binding | Never mistake confirm/mandatory for all targets receiving |
| T16 | Scale workers from 2 to 10 | Measure throughput/DB bottlenecks; never assume linear scaling |

## 18. Self-check questions

1. **Using RabbitMQ for request–reply while the HTTP controller still waits for the reply: is the experience synchronous or asynchronous?** — Synchronous to the user.
2. **Why doesn't `RabbitTemplate.replyTimeout` guarantee the worker rolled back?** — Timeout only means the client received no timely reply; the worker may have executed the side effect.
3. **Does `202 Accepted` mean the job is guaranteed `SUCCEEDED` in the future?** — No. It only confirms acceptance for processing; final execution can still fail.
4. **When is `201 Created` more accurate than `202`?** — When the resource is already created/committed and the API confirms that work succeeded.
5. **Why shouldn't you return `202` before the DB commits the job/outbox?** — The user could receive accepted while the job vanishes on process/broker failure.
6. **Is `statusUrl` still needed when using SSE/WebSocket?** — Yes, because push messages can be missed and clients need to fetch snapshots.
7. **How do `correlationId` and `Idempotency-Key` differ?** — Correlation matches replies to requests; idempotency prevents repeating side effects of the same business operation.
8. **The user clicks Cancel right as a worker finishes. Is `CANCELLED` guaranteed?** — No; cancellation is best-effort and can race with completion.
9. **Once a failed message enters the DLQ, does the UI automatically know the job is `FAILED`?** — Not yet. You need job state updates, watchdogs, or a DLQ consumer.
10. **Why isn't publisher confirm `ack=true` proof that the user's task is finished?** — It only signals broker publish handling; consumers and DB work happen later.
11. **What is the strength of hybrid sync-create + async-process?** — Provides a durable ID/resource immediately without holding HTTP open for background work.
12. **If downstream needs 20 seconds while UX has a 1-second deadline, can broker RPC solve it?** — Not if still waiting for the reply; change UX, cache, optimize, or use async jobs.
13. **Why is idempotency still needed in synchronous REST?** — Timeouts after server commit can cause clients to retry the same side effect.
14. **How do you handle a user leaving the page while an export runs?** — Backend keeps running the job, and the user queries it later with their job ID and proper authorization.
15. **When should you return `429` instead of `202`?** — When rejecting work due to quotas/rate limits before accepting the job; never give fake acceptance.
16. **Does Direct Reply-To durably store replies on client disconnect?** — No; replies are at-most-once and can drop, requiring timeouts and idempotent retries.
17. **Which metrics show whether async serves UX well?** — Time to acknowledgement, time to result, completion rate, backlog age, retry rate, and user feedback.

## 19. Pre-production design checklist

- [ ] UI contract clearly defines **accepted**, **processing**, **final success**, and **failure**.
- [ ] Synchronous calls are used only where deadlines and SLOs hold realistically; no unbounded call chains.
- [ ] If using RabbitMQ RPC: reply timeout, correlation, late-reply handling, and idempotency are in place.
- [ ] If using async jobs: `202` returns only after durable persistence, with `jobId/statusUrl` and authorized endpoints.
- [ ] State machine and terminal states exist; stuck jobs are caught via watchdogs/leases.
- [ ] `Idempotency-Key`/event ID, unique constraints, and bounded retries/backoff are implemented.
- [ ] Outbox or an equivalent durable mechanism handles accepted-but-not-yet-published states.
- [ ] Publisher confirms/returns, consumer acknowledgements, DLQs, and controlled replay workflows are configured.
- [ ] UI progress updates (polling/push) fetch authoritative snapshots on reconnect.
- [ ] Cancellation and compensation policies clearly address already-committed side effects.
- [ ] Admission control/load limits, tenant isolation/quotas, and capacity plans are enforced.
- [ ] Tracing connects HTTP requests through `eventId`/`jobId` to consumers and DB outcomes.
- [ ] Crash tests cover commit–publish, publish–confirm, process–ack, and timeout windows.
- [ ] Retention and security policies govern job state, files, payloads, and logs.

## 20. Conclusion

Choose **synchronous** when users genuinely need immediate answers and the system meets deadlines reliably. **RabbitMQ RPC** is a helpful request–reply tool in the AMQP ecosystem, yet **it does not eliminate synchronous caller waiting**. Choose **asynchronous** when work takes long, results can arrive later, or the system needs backlogs, retries, and resilience across client disconnects. **Hybrid** designs often deliver the best experience: durably persist the critical intake immediately, then process secondary work through queues.

What defines UX is not whether RabbitMQ is used, but whether users know **what state they are in**, **when the final result arrives**, **what to do on error**, and whether the system keeps its promises through timeouts, crashes, and redeliveries.

## References

- [RabbitMQ — RPC tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-six-java): `replyTo`, `correlationId`, RPC replies, duplicate responses, and idempotency.
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to): direct reply-to, at-most-once reply limits, and handling requester disconnects.
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): `convertSendAndReceive`, `replyTimeout`, Direct Reply-To, and `AsyncRabbitTemplate`.
- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, confirms/returns, and converters.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/confirm models and guarantee boundaries.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failures, retries, redeliveries, and idempotency.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicated work queues, delivery limits, and dead-lettering.
- [HTTP Semantics RFC 9110 — `202 Accepted`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3): accepted semantics and status monitors.
- [MDN — HTTP `202 Accepted`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/202): asynchronous responses and status resource examples.
