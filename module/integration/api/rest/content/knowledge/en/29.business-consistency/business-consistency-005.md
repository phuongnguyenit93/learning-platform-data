# Eventual Consistency and Representing In-Progress State

In REST APIs, a server returning a success response to an HTTP request **does not always mean every downstream system and read store has finished updating**. An order-creation command may be accepted, queued, and then processed asynchronously for inventory, payment, or search indexing. If the API simply returns `200 OK` with `"success"`, the client does not know which step succeeded, whether to retry the command, or when the result can be read.

**Eventual consistency** is a model in which replicas or related components may temporarily observe different states, converging to the same state **once updates cease and propagation/application succeeds**. For REST APIs, you must explicitly represent business progress, when results become readable, failure states, and how clients inspect status. This is part of **Business Consistency** in the REST API design module using HTTP and Java/Spring.

After this lesson, you will be able to design operation-tracking resources, return `202 Accepted` with accurate semantics, combine idempotency with a transactional outbox, handle read-model lag, build polling flows, and test intermediate states.

## 1. Two Issues That Often Co-Occur Without Being Identical

Consider an ordering system:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Orders API
    participant DB as Orders DB
    participant P as Outbox publisher
    participant Q as Queue
    participant W as Worker
    participant R as Read model
    C->>A: POST /v1/orders
    A->>DB: Transaction: operation + outbox
    DB-->>A: Commit
    A-->>C: 202 Accepted + Location monitor
    P->>DB: Read outbox after commit
    DB-->>P: Pending event
    P->>Q: Send event
    Q-->>W: Process order (may deliver duplicates)
    W->>DB: Write business state
    W->>R: Update projection asynchronously
    C->>A: GET /v1/operations/op-42
    A-->>C: 200, state=SUCCEEDED
    C->>A: GET /v1/orders/ord-42
    A->>R: Read order
    R-->>A: Updated data
    A-->>C: 200 Order
~~~

The diagram contains **two forms of asynchrony**:

1. **Asynchronous task execution:** the order request is accepted into a workflow, yet the business outcome is not finished when the HTTP response is sent. This is why `202 Accepted` and an **operation/status resource** are typically used.
2. **Eventually consistent read views:** the write succeeded in the primary data source, yet caches, replicas, search indices, or read projections have not caught up yet. A command may already be **complete** in the write store while `GET` against the read model still sees stale data.

Eventual consistency **does not require** using HTTP 202. A `POST` can create a resource immediately in a transaction and return `201 Created`, while a search index updates asynchronously. Conversely, a system can return `202` to enqueue a slow task that reads and writes against a strongly consistent database. Choose the HTTP response based on **what is actually guaranteed at response time**.

### Real-World State Timeline Example

| Point in Time | Write Store | Read Projection | API State to Expose |
| --- | --- | --- | --- |
| Right after accepting command | Operation + outbox record persisted | No order yet | `PENDING`: accepted, not yet complete |
| Worker begins | Task running | Order may not exist yet | `RUNNING` or `PROCESSING` |
| Order write succeeds | Order has new business state | Lagging behind | Operation may be `SUCCEEDED`; document read-model lag clearly |
| Projection catches up | Order persisted | Read view reflects order | Order `GET` returns latest data matching verified version |
| Worker fails | Error recorded or awaiting retry | May still show prior data | `RETRYING` or `FAILED` depending on deterministic outcome |

**Do not conflate** "command accepted," "work started," "source data written," "all replicas updated," and "business process complete." Each milestone must be defined in the API contract.

## 2. Designing Two Resources: Operation and Business Outcome

Example API accepting an order command `POST /v1/orders` and returning a tracking resource at `/v1/operations/{operationId}`.

**Request (with an idempotency key for safe retries):**

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: 4b5239b7-8284-4e52-8d47-6d249f8c019b
Prefer: respond-async

{
  "items": [
    {"sku": "BOOK-42", "quantity": 2}
  ],
  "shippingAddressId": "addr-09"
}
~~~

**Response once the command is accepted and durably persisted for further processing:**

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/37d56011-27b9-4b02-a343-f9e050df4358
Retry-After: 2
Cache-Control: no-store
Preference-Applied: respond-async

{
  "id": "37d56011-27b9-4b02-a343-f9e050df4358",
  "kind": "CREATE_ORDER",
  "state": "PENDING",
  "createdAt": "2026-11-18T09:00:00Z",
  "updatedAt": "2026-11-18T09:00:00Z",
  "version": 1,
  "pollAfterSeconds": 2,
  "_links": {
    "self": "/v1/operations/37d56011-27b9-4b02-a343-f9e050df4358"
  }
}
~~~

`202 Accepted` means **the request has been accepted for processing, but processing has not completed and may still fail later**. It is a **non-committal** response regarding the final outcome. It does not require the server to send another HTTP response on the original connection when the worker finishes; the client needs a separate observation channel. `Location` points to the monitor resource; `Retry-After` suggests when to poll, not a guaranteed completion deadline. If the client sent `Prefer: respond-async` and the server honored that preference, it may return `Preference-Applied: respond-async`; omit that header when preference negotiation is not used.

**Other valid contracts:** If the resource is created immediately with a stable address, `POST` can return `201 Created` and `Location: /v1/orders/ord-42` with `fulfillmentStatus: PENDING` in the body. If a synchronous update completes with the result ready, return `200 OK` or `204 No Content` per contract. Never force slow operations into `202` if there is no trackable state behind it.

### Why Separate the Operation Resource?

- **Business resource** (`/v1/orders/ord-42`) represents the order and domain states such as `CONFIRMED`, `CANCELLED`, and `SHIPPED`.
- **Operation resource** (`/v1/operations/op-42`) represents **execution progress of a command** such as `PENDING`, `RUNNING`, `SUCCEEDED`, and `FAILED`; it can exist before an order ID is even assigned.
- A single order can undergo multiple operations: creation, address change, cancellation request. Each command has its own idempotency key, errors, and timestamps.
- Returning a monitor URI allows frontends, mobile apps, and partners to poll predictably, recover from dropped connections, and decouple HTTP timeouts from long processing times.

Never encode sensitive data in the operation URL; every `GET` on the operation must still validate tenant, principal, and permission to view progress.

## 3. Public State Machine: Controlled State Transitions

A minimal model:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Commit operation
    PENDING --> RUNNING: Worker claims task
    RUNNING --> SUCCEEDED: Outcome confirmed
    RUNNING --> RETRYING: Transient error
    RETRYING --> RUNNING: Controlled retry
    PENDING --> CANCELLED: Cancelled before run
    RUNNING --> FAILED: Permanent error
    RETRYING --> FAILED: Retry budget exhausted
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

These states are an **illustrative contract**, not an HTTP-standardized enum. For systems with compensating steps, add `COMPENSATING`, `COMPENSATED`, or `NEEDS_REVIEW`. Never report `CANCELLED` if the task already triggered irreversible external side effects; "cancellation requested" differs from "successfully cancelled."

| State | What the Server Can Assert | What the Client Should Do |
| --- | --- | --- |
| `PENDING` | Command is persisted and queued for processing | Continue polling; do not arbitrarily re-POST |
| `RUNNING` | Processing started; may span multiple steps | Poll with backoff; show "Processing" |
| `RETRYING` | A step hit a transient error; server plans to retry | Wait; do not submit a new business command |
| `SUCCEEDED` | Contract-defined success criteria confirmed | Follow `resultUrl`/result link; verify read readiness if needed |
| `FAILED` | Task terminated without meeting success criteria | Show safe error message and follow recovery instructions |
| `CANCELLED` | Cancellation confirmed per defined semantics | Do not treat as a network error to retry indefinitely |

Enforce **valid transitions**, monotonically increasing versions, and conditional updates (compare-and-set or optimistic locking) so duplicate workers never revert a terminal state. Example:

~~~sql
UPDATE api_operation
   SET state = 'RUNNING',
       version = version + 1,
       updated_at = CURRENT_TIMESTAMP
 WHERE id = :operation_id
   AND state IN ('PENDING', 'RETRYING')
   AND version = :expected_version;
~~~

If 0 rows are affected, the worker must re-read state to decide whether to skip or proceed appropriately. **Never** let a delayed event overwrite `SUCCEEDED` back to `RUNNING`. Workers may also need claim/lease tokens and checks to prevent two consumers from executing non-idempotent side effects concurrently.

### Concrete Progress and Status

Do not fabricate "99%" if the system cannot measure progress. For workflows with a known number of steps, you can return:

~~~json
{
  "id": "37d56011-27b9-4b02-a343-f9e050df4358",
  "state": "RUNNING",
  "phase": "RESERVING_INVENTORY",
  "completedSteps": 1,
  "totalSteps": 3,
  "version": 3,
  "updatedAt": "2026-11-18T09:00:03Z",
  "pollAfterSeconds": 2
}
~~~

If step counts can vary, return `phase` or a message such as `"Confirming inventory"` and omit `percentage`. Choose stable labels for UI/SDK handling; never expose queue topology, database internals, stack traces, or other tenants' data. On retries, already completed steps may need to re-run; clarify whether progress is an estimate or confirmed milestones.

## 4. Request HTTP Status vs Business State Inside the Body

A common point of confusion is `GET /v1/operations/op-42` returning `200 OK` even when the operation is `FAILED`. This is completely valid: **HTTP 200 means fetching the status resource succeeded**; the failure of the underlying business command is **data inside that resource**.

**In progress:**

~~~http
GET /v1/operations/37d56011-27b9-4b02-a343-f9e050df4358 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "op-3"
Cache-Control: no-store

{
  "id": "37d56011-27b9-4b02-a343-f9e050df4358",
  "state": "RUNNING",
  "phase": "RESERVING_INVENTORY",
  "version": 3,
  "pollAfterSeconds": 2
}
~~~

**Completed successfully:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "op-6"
Cache-Control: no-store

{
  "id": "37d56011-27b9-4b02-a343-f9e050df4358",
  "state": "SUCCEEDED",
  "version": 6,
  "result": {
    "resourceType": "order",
    "id": "ord-42",
    "url": "/v1/orders/ord-42"
  },
  "completedAt": "2026-11-18T09:00:08Z"
}
~~~

**Completed with failure:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "37d56011-27b9-4b02-a343-f9e050df4358",
  "state": "FAILED",
  "error": {
    "type": "https://api.example.com/problems/stock-unavailable",
    "title": "Insufficient stock",
    "status": 409,
    "code": "OUT_OF_STOCK",
    "detail": "One item does not have enough available quantity."
  },
  "version": 7,
  "completedAt": "2026-11-18T09:00:09Z"
}
~~~

In the final example, the `error` object uses familiar **Problem Details (RFC 9457)** fields to describe *the business error inside the operation*. `status: 409` describes the corresponding error category had it been processed synchronously; **the actual HTTP status of the operation GET remains 200**. Document this clearly in the contract so clients do not misinterpret 200 as order-placement success. Custom error codes may be used instead of Problem Details fields if clearly specified.

### HTTP Status Selection Table

| Situation | HTTP | Meaning |
| --- | --- | --- |
| Valid POST accepted for deferred processing | **202 Accepted** | Must monitor; final outcome not yet promised |
| POST created resource and committed | **201 Created** | `Location` points to created resource |
| GET on existing, authorized operation | **200 OK** | Body reports running, succeeded, or failed |
| GET on unchanged operation version with valid conditional header | **304 Not Modified** | Client may keep cached representation |
| GET on nonexistent operation or hidden from another tenant | **404 Not Found** | Never confirm existence of unauthorized resources |
| Operation retention expired and server knows it existed | **410 Gone** (*per contract*) | Monitor purged; client must use another lookup path |
| POST reusing idempotency key with **different** body | **409 Conflict** | Cannot reuse key for a different command |
| POST fails schema validation or caller lacks permission | **400/422**, **401/403** | Rejected immediately; no work created |
| Service unable to accept new work | **429** or **503** depending on cause | Do not claim queued unless durably persisted |

Returning `303 See Other` from a completed monitor to point clients to the result resource is an option, though many clients auto-follow redirects and lose the terminal operation state. **GET returning 200 with `result.url` is usually easier to work with**; pick one approach and document it in OpenAPI.

## 5. Read-Model Lag: Handling Read-Your-Writes and Data Versioning

Suppose the order-creation transaction commits at 09:00:08 and marks the operation `SUCCEEDED`, while Elasticsearch or a read replica catches up at 09:00:10. If the client immediately calls `GET /v1/orders/ord-42` against the read model, it may see `404` or stale data.

You must **define the completion milestone** and **read guarantee**:

- **Option A — Immediately readable result:** mark `SUCCEEDED` only when the data at `result.url` is readable under the API's published consistency criteria. Read from the write store to satisfy read-after-write flows if needed.
- **Option B — Distinguish command completion from projection readiness:** mark `SUCCEEDED` when the write store commits alongside `projectionStatus: PENDING`, switching to `READY` once the read view reaches the required version. Clients wait for `READY` when immediate visibility in the projection is needed.
- **Option C — Version-gated reads:** the command response includes a `writeVersion` or `consistencyToken`; subsequent GETs request data of **at least** that version, allowing the server to wait boundedly or fall back to the primary. If timed out, return a structured error/progress state rather than returning stale data as latest.

Example extended contract while the projection is still lagging:

~~~json
{
  "state": "SUCCEEDED",
  "result": {
    "id": "ord-42",
    "url": "/v1/orders/ord-42",
    "writeVersion": 12
  },
  "projection": {
    "state": "PENDING",
    "observedVersion": 10,
    "requiredVersion": 12
  }
}
~~~

Once the projection converges:

~~~json
{
  "state": "SUCCEEDED",
  "result": {
    "id": "ord-42",
    "url": "/v1/orders/ord-42",
    "writeVersion": 12
  },
  "projection": {
    "state": "READY",
    "observedVersion": 12,
    "requiredVersion": 12
  }
}
~~~

Versions in this example are meaningful only within **the same stream/version domain**; never compare two numbers from unrelated sequences. In multi-partition event pipelines, track per-partition offsets or an appropriate consistency token instead of assuming a cheap global sequence exists. Moreover, replicas can miss updates due to errors, so eventual consistency **never guarantees a fixed convergence deadline** without SLOs, retries, drift detection, and repair workflows.

Certain reads should never rely on lagging replicas: balance transfers, credit-limit checks, and oversell prevention must use transactions, locks/conditional updates, unique constraints, or coordination directly against the **authoritative data source**.

### Caching and ETags

As operation status evolves, you can emit `ETag: "op-6"` matching the representation version. Clients send `If-None-Match: "op-6"`; if unchanged, the server returns `304 Not Modified`. This saves response bandwidth, **not polling request volume**, so rate limits and backoff remain essential. `Cache-Control: no-store` suits sensitive order statuses; the server can still evaluate conditional GETs under HTTP semantics. If caching public monitors, define `Cache-Control` and `Vary` carefully and never cache across users or tenants.

Avoid issuing an `ETag` or version derived solely from `state` changes: whenever `progress`, `projectionStatus`, `result`, or `error` changes, the representation version/validator must change too so clients do not miss updates.

## 6. Durable Command Acceptance: Idempotency and Transactional Outbox

**Dangerous failure mode:** the API writes "accepted" to the DB and crashes before publishing the message. The client already received `202`, yet no worker ever learns about the work. The fix is to **write both the operation and outbox record in the same DB transaction**, and then have a publisher read the outbox to emit events. If the transaction cannot commit, **never return `202`**.

~~~mermaid
flowchart LR
    C[Client POST] --> A[API: validate, auth, idempotency]
    A --> T[DB transaction]
    T --> O[(Operation + idempotency row)]
    T --> X[(Outbox event)]
    X --> P[Publisher with retry]
    P --> B[(Broker)]
    B --> W[Idempotent worker]
    W --> S[(Business state)]
    S --> R[Read projection]
~~~

**Illustrative SQL schema** (for PostgreSQL; operational indexes/constraints abbreviated):

~~~sql
CREATE TABLE api_operation (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    action VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    state VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    result_uri TEXT,
    error_code VARCHAR(80),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (tenant_id, action, idempotency_key)
);

CREATE TABLE outbox_event (
    id UUID PRIMARY KEY,
    operation_id UUID NOT NULL REFERENCES api_operation(id),
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE consumed_event (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Key rules:

1. Scope idempotency keys explicitly, e.g., **tenant + action + key**, and compare the **hash of the canonicalized request**. Same key + same payload must return the **same operation** without creating a second order; same key + different payload returns `409`. Hashing must specify semantically significant fields rather than depending on irrelevant JSON property order.
2. `UNIQUE` protects against races when two instances receive the same key concurrently. Do not just run `SELECT` then `INSERT` while ignoring contention; use conflict-safe inserts and read the winning row in an appropriate transaction.
3. Persist the operation and outbox **atomically in the same DB transaction**. Redis caches or Kafka publishes do not natively join standard SQL transactions via a single statement; the outbox closes the "committed DB, lost message" gap.
4. The publisher can deliver **at least once**: e.g., it sends successfully and crashes before updating `published_at`. Consumers must be **idempotent**: record `consumed_event` in the same transaction as local business changes, or enforce unique business keys / conditional updates.
5. Broker "exactly once" does not guarantee a payment provider or warehouse call runs only once. When side effects cross transaction boundaries, pass provider idempotency keys where supported, plus reconciliation and compensation workflows.
6. Operation records have a defined lifecycle and retention period; do not purge idempotency keys prematurely while clients may still retry old requests. Document the retention policy in API docs.

When a client resends the **same key** after the operation has finished, the server still returns the **same operation**; HTTP can return `200 OK` with the terminal representation, or replay the stored response per idempotency contract. Avoid continuing to return `202 Accepted` as if work were still pending when the body describes a terminal state. Clients should inspect `state`, `result`, and `error`.

Without a message broker, a DB worker can poll the job/outbox table using safe claiming such as `FOR UPDATE SKIP LOCKED` or leases. Either way, ensure two workers do not execute the same non-idempotent side effect concurrently.

## 7. Java/Spring: REST Controller for Operation Status

This code uses Spring Boot 3.x, Java 17+, Spring MVC, and a transaction-managing application service. The example isolates domain interfaces to focus on the **REST contract**; repositories, the outbox publisher, and business execution must follow the principles above.

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;
import java.net.URI;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1")
public class OrderCommandController {
    private final OperationService operations;

    public OrderCommandController(OperationService operations) {
        this.operations = operations;
    }

    @PostMapping(value = "/orders",
                 consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OperationView> submit(
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @Valid @RequestBody PlaceOrderRequest request,
            Authentication authentication) {

        // Resolve tenant from verified principal, never from arbitrary JSON/headers.
        String tenantId = TenantIdentity.from(authentication);
        OperationView operation =
            operations.acceptOrder(tenantId, idempotencyKey, request);

        URI monitor = URI.create("/v1/operations/" + operation.id());
        // If the same Idempotency-Key is retried after completion,
        // return the terminal representation with 200 and the same monitor URI.
        boolean terminal = switch (operation.state()) {
            case "SUCCEEDED", "FAILED", "CANCELLED" -> true;
            default -> false;
        };
        if (terminal) {
            return ResponseEntity.ok()
                .location(monitor)
                .cacheControl(CacheControl.noStore())
                .body(operation);
        }
        return ResponseEntity.accepted()
            .location(monitor)
            .header("Retry-After", "2")
            .cacheControl(CacheControl.noStore())
            .body(operation);
    }

    @GetMapping("/operations/{id}")
    public ResponseEntity<OperationView> getOperation(
            @PathVariable UUID id,
            Authentication authentication) {

        String tenantId = TenantIdentity.from(authentication);
        OperationView operation = operations.getVisible(tenantId, id);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(operation);
    }

    public record PlaceOrderRequest(
        @NotEmpty @Size(max = 100) List<@Valid Line> items,
        @NotBlank String shippingAddressId
    ) {}

    public record Line(
        @NotBlank String sku,
        @Min(1) int quantity
    ) {}

    public record OperationView(
        UUID id,
        String kind,
        String state,
        long version,
        Instant createdAt,
        Instant updatedAt,
        Integer pollAfterSeconds,
        ResultLink result,
        OperationError error
    ) {}

    public record ResultLink(String resourceType, String id, URI url) {}
    public record OperationError(String code, String message) {}
}

// Illustrative interface. Needs DB transaction + outbox implementation.
interface OperationService {
    OrderCommandController.OperationView acceptOrder(
        String tenantId,
        String idempotencyKey,
        OrderCommandController.PlaceOrderRequest request
    );

    OrderCommandController.OperationView getVisible(String tenantId, UUID id);
}

// Example adapter for an OAuth2 Resource Server with verified JWTs.
final class TenantIdentity {
    private TenantIdentity() {}
    static String from(Authentication authentication) {
        if (!(authentication instanceof JwtAuthenticationToken jwtAuth)) {
            throw new AccessDeniedException("JWT authentication required");
        }
        String tenant = jwtAuth.getToken().getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new AccessDeniedException("Tenant claim missing");
        }
        return tenant;
    }
}
~~~

**What must be completed for production:** `TenantIdentity.from()` assumes Spring Security has validated a **genuine JWT** and your system manages the `tenant_id` claim. Configure signature, issuer, and audience verification and verify user membership in that tenant; if using sessions or another principal type, swap the adapter accordingly. Never accept a client-supplied tenant. `OperationService` must validate the idempotency key (length/format), verify shipping address ownership, hash the request, enforce unique constraints, commit operation + outbox, and throw appropriate HTTP exceptions if it cannot accept the work. When seeing the same idempotency key, the service must return the exact prior operation—even if the initial POST returned 202 and the client disconnected.

If adding `ETag` to the monitor, version the **full representation** and handle `If-None-Match` per HTTP (for instance, `WebRequest.checkNotModified` in Spring MVC) to return 304. Avoid naive single-string comparisons if you need to support multiple ETags, wildcards, and weak validators.

### Service Transaction Pseudocode

~~~text
acceptOrder(tenant, idempotencyKey, request):
  validate key, request, authentication & resource authorization
  fingerprint = SHA-256(canonicalBusinessPayload(request))
  BEGIN TRANSACTION
    try INSERT operation(
        tenant, action="CREATE_ORDER",
        idempotencyKey, fingerprint, state="PENDING")
    if UNIQUE(tenant, action, key) conflicts:
        load existing operation
        if fingerprint differs: reject with 409
        return existing operation (do not create a second outbox row)
    INSERT outbox_event(
        id=new-event-id,
        operationId=operation.id,
        type="CREATE_ORDER_REQUESTED",
        payload=validated command)
  COMMIT
  return operation PENDING as HTTP 202

worker(event):
  if already applied event or operation terminal: acknowledge safely
  claim operation with lease/version check
  apply business transition idempotently
  write business state + operation state in appropriate transactions
  on transient failure: schedule bounded retry with backoff
  on permanent failure: mark FAILED with safe error code
  publish state/projection events reliably
~~~

In real code, handling unique constraint collisions depends on DB and framework transaction behavior: after a failed insert, the transaction may be marked rollback-only; use an appropriate insert-on-conflict statement or a separate transaction boundary to safely load the existing record. The pseudocode specifies the invariants, not catching an exception and continuing inside an aborted transaction.

## 8. Polling, Retry-After, and Alternative Update Channels

Clients should not poll every few milliseconds. Provide `pollAfterSeconds` or `Retry-After`, combine **backoff + jitter + deadlines**, and handle all terminal states cleanly. Condensed JavaScript example:

~~~javascript
const terminal = new Set(["SUCCEEDED", "FAILED", "CANCELLED"]);

async function pollOperation(monitorUrl, signal) {
  const startedAt = Date.now();
  const maxWaitMs = 60_000;
  let delayMs = 2_000;

  while (Date.now() - startedAt < maxWaitMs) {
    if (signal?.aborted) throw new DOMException("Aborted", "AbortError");

    const response = await fetch(monitorUrl, {
      credentials: "include",
      cache: "no-store",
      signal
    });

    if (response.status === 401 || response.status === 403) {
      throw new Error("Not authorized to view operation status");
    }
    if (response.status === 404 || response.status === 410) {
      throw new Error("Tracking resource is no longer accessible");
    }
    if (!response.ok) {
      throw new Error("Failed to read status: HTTP " + response.status);
    }

    const op = await response.json();
    if (terminal.has(op.state)) return op;

    // Server gives a hint; client caps it to protect UX.
    const seconds = Math.max(1, Math.min(15, op.pollAfterSeconds ?? 2));
    delayMs = Math.max(delayMs, seconds * 1000);
    const jitterMs = Math.floor(Math.random() * 300);
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        signal?.removeEventListener("abort", onAbort);
        resolve();
      }, delayMs + jitterMs);
      function onAbort() {
        clearTimeout(timer);
        reject(new DOMException("Aborted", "AbortError"));
      }
      signal?.addEventListener("abort", onAbort, { once: true });
    });
    delayMs = Math.min(delayMs * 1.5, 15_000);
  }
  throw new Error("Timed out waiting; operation may still be processing");
}
~~~

This snippet demonstrates a polling loop, not a full production HTTP client: production needs handling for `429`/`503` with `Retry-After`, budgeted network retries, origin/CORS rules, per-request timeouts, and strict overall deadline caps (including a single request or sleep outlasting the deadline). **A client polling timeout does not mean the server operation failed.** Clients must be able to look up the monitor URI again after a page reload, while avoiding public storage of sensitive details.

Beyond polling:

| Progress Channel | Good Fit | Requirements |
| --- | --- | --- |
| **Polling GET operation** | Compatible with nearly every client | Backoff, deadlines, ETag, rate limits |
| **Server-Sent Events (SSE)** | UIs needing unidirectional live updates | Connections drop; needs reconnect and anti-loss recovery |
| **WebSocket** | Bidirectional / high-frequency real-time events | Auth, reconnect, heartbeats, backpressure |
| **Webhook callback** | Server-to-server integrations | Payload signing, anti-replay, retries, deduplication, independent receiver |

Never send a single notification and immediately delete the operation: offline clients would never learn the outcome. Retain the lookup resource for the published retention window; SSE/webhooks are **supplemental delivery channels**, not the sole source of truth.

## 9. Errors, Retries, Timeouts, and Business Compensation

Asynchronous workflows span multiple systems and encounter diverse failures:

| Scenario | Controlled Response |
| --- | --- |
| API fails before committing operation/outbox | Return appropriate 4xx/5xx; **never claim work was accepted** |
| Commit succeeds, 202 response lost | Client retries with **same idempotency key**; API returns existing operation |
| Publisher sends event and crashes before marking outbox | Redelivery may occur; consumer must be idempotent |
| Worker partially processes then gets killed | Resume/retry with checkpoints and idempotent side effects |
| Payment provider times out, unclear if charged | Mark outcome **indeterminate** and reconcile via provider idempotency/reference; never blind-charge again |
| Retry budget exhausted on permanent error | `FAILED`/`NEEDS_REVIEW` with safe error code and recovery guidance |
| One step succeeds, later step fails | Run **compensation** if allowed by business rules; do not declare final outcome too early |
| Read projection lags or stalls | Monitor lag/offsets, repair/replay; separate write source from read view |
| User requests cancel while worker is active | Check cancellability, control races; `CANCEL_REQUESTED` ≠ `CANCELLED` |

**Sagas/compensation** manage multi-system workflows lacking an overarching ACID transaction. For example, reserve stock → capture payment → create shipment: if shipment creation fails, the system refunds payment and releases stock per business rules. However, compensation **is not an instant ACID rollback** and compensating steps themselves can fail; the right state may be `COMPENSATING` or `NEEDS_REVIEW`. Never pair `FAILED` with a promise of "zero side effects" unless verified.

Distinguish timeouts:

- **HTTP timeout:** the client stopped waiting, while the server may still be running.
- **Job deadline:** a server-enforced business time limit; may trigger cancellation, compensation, or review.
- **Downstream timeout:** does not prove the downstream did not execute; requires idempotency and reconciliation.
- **Convergence SLO:** a latency target for projection updates (e.g., p99 within seconds), not a mathematical guarantee of eventual consistency.

An operation with an unverified outcome **must not automatically** transition to `FAILED` simply because the final polling call timed out. Expose `RETRYING`, `AWAITING_CONFIRMATION`, or `NEEDS_REVIEW` matching what the system actually knows.

## 10. Security and Observability

An operation monitor can reveal SKUs, payment status, shipping addresses, or identity-verification states. Protect it like any business resource:

- Enforce authentication and **tenant/owner authorization** on every POST and GET. Hard-to-guess UUIDs do not replace authorization; return `404` intentionally when hiding other tenants' operations.
- Never place access tokens, secrets, or personal data in monitor URLs; never expose stack traces, queue payloads, SQL, or raw payment-provider responses inside `error`.
- Rate-limit both command submission and GET polling. A screen with thousands of tabs polling every 100 ms can overload services even with few actual jobs.
- Cap command size, item count, per-tenant concurrency, and retention periods for operations, outbox rows, and DLQs. Do not retain sensitive payloads longer than necessary.
- Propagate `correlationId`/`traceId` to link POST → operation → outbox → consumer → projection. When surfacing trace IDs to clients, ensure they reveal no infrastructure details or other users' identifiers.

**Metrics to track:** end-to-end latency from acceptance to `SUCCEEDED`/`FAILED`; long-pending rate; queue age and depth; retry counts; DLQ counts; projection lag; stuck operations; idempotency conflicts; accepted POSTs, polling GETs, HTTP 429s, and downstream errors. Alert on SLOs rather than HTTP 2xx alone: an API can keep returning `202` happily while zero jobs complete.

## 11. Testing the Contract and Distributed Failures

To avoid "green tests while losing orders in production," test **invariants** under race conditions—not just a single happy path.

| Test Case | How to Construct | Expected Result |
| --- | --- | --- |
| Accept new command | Valid POST with fresh key | 202, `Location` to operation, state `PENDING` |
| Invalid input | Malformed JSON / insufficient scope | 400/422 or 401/403; no outbox created |
| Duplicate key, same body | Concurrent/repeated POSTs across instances | One operation and one business command; returns existing monitor |
| Duplicate key, different body | Change quantity while keeping key | 409, no new operation created |
| Crash after DB commit before publish | Kill publisher | Outbox persists; restarted/other publisher delivers it |
| Broker delivers duplicate message | Send same `eventId` twice | Business side effect applied once in net outcome |
| Worker killed after external call | Timeout/kill before persisting result | Retry/reconcile with idempotency key; no double charge |
| Read model lag | Pause projection consumer | Operation does not falsely claim read readiness; catches up after replay |
| Out-of-order state events | Deliver `RUNNING` event after `SUCCEEDED` | Terminal state/version never reverts |
| Unauthorized operation GET | Different tenant requests real UUID | 404/403 per contract, zero data leaked |
| Aggressive polling | High-frequency client polling | Quotas, ETag/backoff protect the service |
| Retention expired | GET purged operation | 404 or 410 per contract with guidance to check result |
| Permanent failure | Out of stock, retry budget spent | Explicit terminal state/error code; never stuck in 202 forever |

### MockMvc Example Verifying Initial Response

Assuming a mocked service returns a `PENDING` operation and Spring Security Test provides a valid principal:

~~~java
@Test
void postReturnsAcceptedWithOperationLocation() throws Exception {
    mockMvc.perform(post("/v1/orders")
            .with(jwt()) // Spring Security Test; add valid tenant claim
            .header("Idempotency-Key", "cmd-2026-001")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "items": [{"sku":"BOOK-42","quantity":2}],
                  "shippingAddressId":"addr-09"
                }
                """))
        .andExpect(status().isAccepted())
        .andExpect(header().string("Location",
                startsWith("/v1/operations/")))
        .andExpect(jsonPath("$.state").value("PENDING"));
}
~~~

This is a **test snippet**; wire a mock `OperationService`, security principal/tenant adapter, and JUnit/MockMvc/Hamcrest imports in your application. This test verifies only the HTTP contract; real integration tests with PostgreSQL + outbox worker/broker (including crash/restart simulation) are required to prove durable acceptance and zero duplicate side effects.

### Key Acceptance Criteria

1. Right after returning `202`, **querying the DB finds committed operation and outbox rows**; a worker can recover and process them after a restart.
2. Submitting the same command twice with the same key across two instances never creates two operations, orders, or payments.
3. Monitor `GET` does not treat HTTP 200 as proof of business success; clients inspect `state` and `result`/`error`.
4. When read models lag, the API does not imply `SUCCEEDED` means "live in search" unless verified.
5. When a worker fails, the job moves to retry, failure, compensation, or monitored review—never stuck in `RUNNING` indefinitely.

## 12. Hands-on Exercises

**Exercise 1 — HTTP Design.** A report-export API takes 30–90 seconds. Design `POST /v1/reports` with `Idempotency-Key`, `202 Accepted`, monitor `Location`, and status payloads for `PENDING`, `RUNNING`, `SUCCEEDED`, and `FAILED`. Specify operation retention, how clients download results, and how empty-input errors are reported.

**Exercise 2 — Distinguish Three Milestones.** `POST /v1/orders` returns 202 in 20 ms; a worker writes the order at 2 seconds; Elasticsearch updates at 4 seconds. At second 3: (a) what state should the operation show if completion is defined at the write store? (b) what might a `GET` via Elasticsearch return? (c) how can `writeVersion`/`projectionStatus` or the write store ensure the user sees the new order?

**Exercise 3 — Prevent Duplicates.** Two concurrent requests with the same tenant, `Idempotency-Key`, and body hit two different instances. Design the unique constraint, the operation+outbox creation transaction, and logic returning the existing monitor. Retry with a modified body using the same key; choose the appropriate status.

**Exercise 4 — Failure Simulation.** Write an integration test that stops the worker right after the payment provider returns success but before updating the DB. Restart the worker and prove the customer is not charged twice. Point out where provider idempotency/reconciliation is mandatory and where local transactions suffice.

**Exercise 5 — Unambiguous UI.** A screen immediately displays `"Order created!"` right after receiving 202. Rewrite the UI state flow for users, covering dropped networks, out-of-stock jobs, lagging projections, and revisiting the page a few minutes later.

**Self-check hints:** Exercise 1 needs a monitor URI, terminal states, and retention; 202 never means the report is finished. Exercise 2 at second 3 may show `SUCCEEDED` at the write source while projection is still `PENDING`; use a version floor or read-after-write. Exercise 3 uses a unique constraint on tenant/action/key, replays the existing operation on matching fingerprint, and returns `409` on mismatch. Exercise 4 cannot infer payment did not execute on timeout; reconcile via provider idempotency/reference. Exercise 5 should show "Processing," safely persist the monitor URI, poll with backoff, announce success/failure only when confirmed, and clearly handle lagging read views.
