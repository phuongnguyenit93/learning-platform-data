# Idempotent Methods and Request-Specific Retry Conditions

When an HTTP client encounters a timeout, connection reset, or HTTP 503, the common reflex is to resend the request. However, for a request that creates a payment, places an order, or deducts inventory, the first send may **already have been processed and committed by the server** even though the client never received a response. Resending blindly can create two charges or two orders. Conversely, failing to retry a data-reading GET on a transient DNS error can unnecessarily hurt resilience.

To retry safely, you must answer three separate questions:

1. **Does the HTTP method have idempotent semantics?**
2. **Is the specific request to this endpoint truly idempotent under the business contract?**
3. **Can the client resend the same request completely, under control, and within the deadline?**

This lesson belongs to the **Safe Retries** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, focusing on designing reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, and connection management. We will distinguish safe/idempotent methods, analyze unknown outcomes after network failures, use idempotency keys, guard updates conditionally with ETag/version, verify body replayability, and build retry policies with deadlines, backoff, jitter, and retry budgets. Examples use HTTP semantics per RFC 9110, Java 17+, and Spring WebClient/Reactor where appropriate.

> **Core Principle:** Do not retry merely because "an exception occurred" or "the status is 5xx." Retry only when the request can be safely re-executed per semantics/contract, the body is replayable, the error belongs to a recoverable category, and sufficient time/retry budget remains.

## 1. What is Idempotency?

An **idempotent** operation is one where executing it multiple times with the same intent and the same conditions has the **same intended effect on server state as executing it once**.

For example, setting an account status to `SUSPENDED` twice does not leave the state different from setting it once. Deleting an already-deleted resource also does not change the final state compared to the first deletion.

Idempotency **does not require** responses across calls to be identical:

- The first `DELETE /users/42` may return `204 No Content`.
- The second call may return `404 Not Found`.
- If the final state remains "user 42 does not exist," the intended effect of DELETE is still idempotent.

Conversely, an endpoint might always return `200 OK` on every call while still creating duplicate side effects on the server. Receiving the same status code does not prove idempotency.

### Idempotency is not the same as safe or cacheable

According to HTTP semantics:

- **Safe:** the client does not request and does not expect the server to perform any business state change. Read operations like GET/HEAD are typical examples.
- **Idempotent:** executing the same request multiple times has the same intended effect on the server as once.
- **Cacheable:** the response can be stored and reused according to caching semantics. This is a distinct property depending on method, status, and headers.

```mermaid
flowchart TD
    A["HTTP method / endpoint"] --> B{"Requests a state change?"}
    B -->|No| C["Semantically safe"]
    B -->|Yes| D["Not safe"]
    C --> E{"Repeating same request has same intended effect?"}
    D --> E
    E -->|Yes| F["Idempotent"]
    E -->|No| G["Non-idempotent"]
    F --> H["Can consider retry if body, error, and deadline allow"]
    G --> I["Retry only with dedicated guarantee: idempotency key / contract"]
```

A semantically safe operation under HTTP is also idempotent, but an idempotent operation like PUT/DELETE is not necessarily safe: it can alter server state. Idempotency does not mean "no side effects"; it means **intended effects are not multiplied when the request is repeated**.

## 2. Which HTTP methods are defined as idempotent?

RFC 9110 defines method semantics. The following table summarizes common methods:

| Method | Safe? | Idempotent? | Primary meaning |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Retrieve a representation of the resource |
| `HEAD` | Yes | Yes | Retrieve metadata like GET, without a response body |
| `OPTIONS` | Yes | Yes | Query capabilities/communication options of the resource or server |
| `TRACE` | Yes per HTTP semantics | Yes | Diagnostic loop-back; often disabled for security reasons |
| `PUT` | No | Yes | Create or replace the state of the resource at the target URI |
| `DELETE` | No | Yes | Delete the resource/remove association per semantics |
| `POST` | No | Not guaranteed | Process content according to the resource's specific semantics |
| `PATCH` | No | Not guaranteed | Apply a patch document; repeatability depends on patch operations |
| `CONNECT` | No | No | Establish a tunnel; not a normal request for automatic retry |

The table shows standard method semantics, **not a guarantee that every API implements them properly**. A poorly written GET may record views or deduct money; a PUT might be implemented with a counter-increment side effect. If a server violates HTTP semantics, the client must rely on the actual contract and consider fixing the API.

### PUT: setting target state

```http
PUT /v1/users/42/preferences
Content-Type: application/json

{"language":"vi","notificationsEnabled":false}
```

The intent is for the preferences resource at this URI to have the representation in the payload. Resending the same PUT normally leaves the desired state unchanged.

If the endpoint actually implements "each PUT creates a new billing version," then it has different semantics from a typical idempotent PUT; the contract must be fixed or a separate operation designed.

### DELETE: deleting the same resource multiple times

```http
DELETE /v1/carts/42/items/sku-9
```

After the first call, the item is no longer in the cart. The next call may still return 204, or return 404 depending on the contract. The response may differ, but the final state remains that the item does not exist.

DELETE on a URI representing "delete a session" can have complex business consequences; you must ensure repetition does not accidentally delete a newly created resource under the same URI. Versions/ETags or non-reused identifiers help avoid ABA-style races.

### POST: not inherently idempotent

```http
POST /v1/orders
Content-Type: application/json

{"customerId":"c-42","sku":"SKU-9","quantity":1}
```

Two POSTs may create two different order IDs. If the client times out after the server commits the first one, resending the request can create a second order. To retry POST safely, you need a **server-supported dedicated mechanism**, such as an idempotency key or a client-determined resource URI with PUT semantics.

### PATCH: depends on the patch document

These two patches have different repeat effects:

```json
{"op":"replace","path":"/status","value":"APPROVED"}
```

```json
{"op":"add","path":"/items/-","value":{"sku":"SKU-9","quantity":1}}
```

`replace` setting status to `APPROVED` is usually idempotent given the same resource/version and no auxiliary side effects breaking semantics. `add` appending an element to the end of a list may add a duplicate on each call, making it non-idempotent. JSON Merge Patch setting the same value is generally idempotent regarding representation state; however, the business contract still needs to consider audits, notifications, versions, and side effects.

**Do not judge PATCH by the method name alone.** Read the patch format and the semantics of each operation.

## 3. An idempotent method does not prove a specific request is safe

The method is only part of the HTTP contract; **a specific request** also depends on URI, body, headers, server behavior, and resource state.

| Specific request | Method semantics | Practical assessment |
| --- | --- | --- |
| `GET /products/42` read-only product | Safe + idempotent | Usually can retry within limits |
| `GET /reports/generate` generates a report each time | GET implemented violating safe semantics | Do not retry blindly; fix API to POST/job resource |
| `PUT /users/42` replaces entire profile with same payload | Idempotent per contract | Can retry if no auxiliary side effects break semantics |
| `PUT /inventory/sku-9` with quantity recalculated by client from current state on each attempt | Each request body may differ | No longer the same operation; retry may deduct multiple times |
| `DELETE /sessions/42` | Usually idempotent | Must ensure ID does not point to a new session after deletion |
| `POST /orders` creates new order | Not idempotent by default | Needs idempotency key or different API design |
| `POST /search` runs query only, no side effects | Can be idempotent per contract | Can retry if server guarantees those semantics |
| `PATCH /cart/42` appends item to list | Depends on patch operation | May create duplicates on retry |
| `PATCH /users/42` sets `status=ACTIVE` | Can be idempotent | Verify side effects/version checks |
| `POST /payments/{id}/capture` | Depends on payment API contract | Must use server-supported operation ID/idempotency semantics |

### Auxiliary side effects also matter

A PUT API might keep resource fields unchanged while sending an email, creating an audit event, emitting a message, or charging a fee on every call. If those side effects are duplicated, the request is not idempotent from a **business perspective** even if the final representation looks identical.

You must define the scope of "effect" in the contract:

- Final resource state?
- Number of financial transactions recorded?
- Number of notifications sent?
- Number of events emitted downstream?
- Number of charges or resource allocations?

For order/payment APIs, what needs protection is usually the **business operation**, not merely the final JSON resource.

## 4. Classifying requests before enabling retries

A client should attach policies by **operation/endpoint**, not just by HTTP method. Example decision table:

| Operation type | Examples | Default retry |
| --- | --- | --- |
| Read without side effects | GET product, HEAD metadata | Can retry transient errors, with deadline |
| Read with large query | POST search confirmed side-effect-free by contract | Can retry if body is replayable |
| Write absolute state | PUT profile to a deterministic representation | Can retry if contract is genuinely idempotent |
| Delete specific resource | DELETE resource with stable identifier | Can retry if ID is not dangerously reused |
| Create new resource | POST create order | Do not auto-retry; requires key/contract |
| Payment/capture | POST payment command | Do not retry blindly; requires idempotency and reconciliation |
| Increment/decrement quantity | POST increment or PATCH append | Not idempotent without dedup |
| Versioned update | PUT/PATCH with `If-Match` | Can retry per policy; 412 requires reading new version and re-deciding |
| File upload | PUT/POST with streaming body | Only when server semantics and body replayability are guaranteed |
| Send an event/message | POST event endpoint | Needs event ID/dedup contract, do not rely on method |

Write an explicit contract for each endpoint, for example:

```text
Operation: Create order
Method: POST
Endpoint: /v1/orders
Side effect: creates one order and emits one OrderCreated event
Idempotency: requires Idempotency-Key
Scope: tenant + operation name + key
Same key + same payload: returns same operation/order result
Same key + different payload: rejects with 409
Concurrent duplicate: only one request executes side effect
Retention: keeps record at least for retry/reconciliation window
Retry: reuse only original key and payload
Unknown outcome: GET /v1/operations/{operationId}
```

A clear policy like the one above helps client and server coordinate. Without these conditions, "safe POST retry" is just an assumption.

## 5. Unknown outcome: the server may have already executed the request

TCP connection failures, timeouts, and HTTP statuses do not always tell what the server did. After the client starts sending bytes, the following can happen:

1. Client has not sent the request body yet; connection fails.
2. Client sends part of the body, then socket resets.
3. Server receives the full body and processes it, but has not committed yet.
4. Server commits business state, but response headers never reach the client.
5. Client receives 200 headers, but the body is cut off before complete decoding.
6. Client receives the full response, but saving the result locally fails.

In many cases, the client only observes `IOException`, `TimeoutException`, `WebClientRequestException`, or an incomplete response. These errors **do not provide definitive proof that the server did not execute the operation**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order API
    participant DB as Database
    C->>S: POST /orders + Idempotency-Key
    S->>DB: Insert order
    DB-->>S: Commit succeeded
    S--xC: Response lost / read timeout
    Note over C: Client does not know order was created
    C->>S: GET /operations/{key}
    S-->>C: SUCCEEDED + orderId
    Note over C: Reconcile, do not create new order
```

### "Request not sent" vs. "request may have been sent"

If DNS lookup fails before a connection exists, that attempt could not have sent the request to the target server. If TCP connect is refused before sending application bytes, that attempt also was not processed by the HTTP server. However, the **logical operation** may have had an earlier attempt; examining only the last attempt's error is insufficient.

If a socket resets after sending the body, the client cannot always know how many bytes the server received or whether it committed. For write requests, the appropriate state may be `UNKNOWN`, requiring a lookup by operation ID or idempotency key.

**Do not turn UNKNOWN into FAILED just because the client has no response.** Doing so easily leads the caller to create a new command when the previous one already completed.


## 6. Idempotency key: protecting POST operations under a server contract

For creations or commands that are not method-idempotent, the client can use an **idempotency key** if supported by the API server. The key is a stable identifier for **one logical operation**, sent intact on every HTTP attempt of that same operation.

RFC 9333 describes the `Idempotency-Key` HTTP header field. Example:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: "7f0e6e6d-5f3b-4db9-9f8b-7f40f42c6a10"

{"customerId":"c-42","sku":"SKU-9","quantity":1}
```

The syntax of the field in RFC 9333 is a Structured Field string, which is why the example has double quotes. Many existing APIs use unquoted keys under their own contracts; the client must follow the exact format published by the server, rather than assuming all APIs use the same syntax.

### Key must remain stable across retries

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order API
    participant DB as Idempotency store + Orders
    C->>C: Generate operationId and key once
    C->>S: POST /orders, key K, payload P
    S->>DB: Atomically reserve K + fingerprint(P)
    S->>DB: Create order and store result
    DB-->>S: Commit
    S--xC: Response lost
    Note over C: Keep same K and P
    C->>S: Retry POST /orders, key K, payload P
    S->>DB: Found K + same fingerprint
    DB-->>S: Return stored result
    S-->>C: Same operation/order result
```

Do not generate the key inside each invocation of the request-sending function. Wrong example:

```java
// Wrong: each retry generates a new key, server sees different operations.
Mono.defer(() -> client.post()
        .header("Idempotency-Key", UUID.randomUUID().toString())
        .bodyValue(payload)
        .retrieve()
        .bodyToMono(OrderResult.class));
```

Generate the key at the **logical operation boundary**, keeping the same payload and key across every attempt:

```java
String idempotencyKey = operation.idempotencyKey(); // Generated/persisted once.
OrderCommand command = operation.command();          // Immutable payload.

Mono<OrderResult> call = Mono.defer(() -> client.post()
        .uri("/v1/orders")
        .header("Idempotency-Key", idempotencyKey)
        .bodyValue(command)
        .retrieve()
        .bodyToMono(OrderResult.class));
```

The snippet above only illustrates keeping the key/payload stable; by itself it **does not add a retry policy**. `Mono.defer` recreates the request publisher per subscription. Ensure `command` re-serializes to the same meaning/body and that the key is durably persisted if the logical operation must survive process restarts.

### How must the server perform deduplication?

Merely accepting an `Idempotency-Key` header without server-side state **does not create idempotency**. The server needs an explicit processing contract:

1. Define the key **scope**, e.g., tenant + API operation + key; never let one tenant collide with another tenant's key.
2. Compute a request fingerprint from the payload and business-relevant fields; the same key with a different payload must be rejected or handled per contract.
3. Atomically reserve the key before executing side effects; two concurrent requests with the same key must not both execute business logic.
4. Persist the result/operation ID durably enough so retried requests can retrieve the prior outcome.
5. Ensure transactional consistency between idempotency state and side effect; do not commit the order and then crash before saving the key/result.
6. Define behavior when the first request is still `IN_PROGRESS`: wait, return 202/409, or provide an operation resource.
7. Retain records long enough for the retry/reconciliation window; keys expiring too early can cause a late retry to trigger the side effect again.

Illustrative behavior table:

| Key state on server | New request | Required contract behavior |
| --- | --- | --- |
| Key never seen | Key K + payload P | Reserve K and execute exactly once |
| Key K in progress | Same payload P | Do not run side effect a second time; return in-progress status or wait |
| Key K completed | Same payload P | Return stored operation/result |
| Key K seen | Payload Q different from P | Reject conflict/validation; do not silently reuse P's result for Q |
| Key belongs to another tenant | Same string K | Do not leak or share results across tenants |
| Record K past retention | Late retry | Semantics depend on retention contract; client must not assume dedup is still active |

### Persisting key and side effect must be consistent

A common implementation puts the idempotency record and business logic in the same database transaction, or uses a transaction/outbox and state machine to ensure recovery. If the order commits while the idempotency record does not, a retry may create a duplicate order. If the record is marked `COMPLETED` before the side effect finishes, the client may receive a false success.

For side effects spanning multiple systems (payment provider, message broker, inventory), you also need an operation ID, outbox/inbox, or deduplication at each boundary; a local idempotency table does not automatically guarantee end-to-end exactly-once execution.

## 7. Conditional requests: ETag, If-Match, and version

A PUT request with idempotent semantics can still suffer a **race** when multiple clients update the same resource. Conditional requests ensure a change is applied only if the resource is still at the version the client read.

For example, the server returns:

```http
HTTP/1.1 200 OK
ETag: "profile-v17"
Content-Type: application/json

{"id":"42","displayName":"An","version":17}
```

The client sends an update:

```http
PUT /v1/users/42
If-Match: "profile-v17"
Content-Type: application/json

{"id":"42","displayName":"An Nguyen"}
```

If the resource was changed by another client, the server may return `412 Precondition Failed`. This protects against lost updates; it is **not a transient error to retry endlessly with the same request**.

### Retrying conditional PUT after a lost response

Suppose the server applied the PUT and the ETag changed to `"profile-v18"`, but the response was lost. The client resends the same PUT with `If-Match: "profile-v17"` and receives 412. This could mean:

- The first attempt succeeded and changed the version.
- Another client modified the resource before our request.
- Another process performed a different update.

Status 412 alone does not tell which branch happened. The client needs to GET the current resource/version, compare with the desired state, and apply business policy. If the server supports an operation ID/idempotency key for updates, that mechanism can return the first attempt's result more clearly.

### If-None-Match for create-if-absent

```http
PUT /v1/configurations/tenant-42
If-None-Match: *
Content-Type: application/json

{"mode":"STRICT"}
```

The `If-None-Match: *` condition requests creating the resource only if it does not yet exist. The first send may succeed, while a repeat receives `412 Precondition Failed` because the resource now exists. The client must reconcile the representation/operation rather than treating every 412 as a server error to retry.

### Idempotent does not mean retries can skip precondition checks

- `If-Match` and `If-None-Match` protect state transitions from racing overwrites.
- 412 requires re-reading state and deciding; do not strip the header just to "make the request pass."
- `ETag` is a representation validator, not necessarily an operation ID.
- Server-side version increments may make the second response differ from the first even though the final effect is still right.
- An idempotent PUT with side effects outside the transaction still needs a contract protecting those side effects.

## 8. The request body must be replayable

A request with idempotent semantics still **cannot be retried** if the client cannot properly recreate the body. Retrying does not just resend the method and URL; it must recreate the payload, signed headers, content length/encoding, and all metadata tied to the same operation.

| Body source | Replayable? | Conditions |
| --- | --- | --- |
| Immutable DTO/record | Usually yes | Same data, same serialization semantics |
| `byte[]` | Yes | Not mutated between attempts |
| Pre-generated JSON string | Yes | Same bytes/charset, unmodified content |
| File path | Possibly | File still exists, content unchanged; open a new stream per attempt |
| Already-read `InputStream` | Usually no | One-shot stream is already at EOF; must reopen from source |
| Multipart upload | Depends | Each part must be reopenable; boundary/signature/content length properly regenerated |
| Hot or one-shot `Flux<DataBuffer>` | Usually no | Publisher may have consumed buffers or does not replay |
| Body streamed directly from socket/device | Usually no | Needs safe spooling/buffering or a dedicated resume protocol |

### File upload example: creating a new stream per attempt

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Path file = Path.of("/data/imports/batch.csv");

Mono<UploadReceipt> upload = Mono.defer(() -> {
    // Each subscription creates a new Resource/read path from the file.
    FileSystemResource resource = new FileSystemResource(file);

    return client.put()
            .uri("/v1/imports/{id}/content", "batch-42")
            .contentType(MediaType.TEXT_PLAIN)
            .body(BodyInserters.fromResource(resource))
            .retrieve()
            .bodyToMono(UploadReceipt.class);
});
```

Illustrative example; the file must be protected from modification between attempts. If the request uses a checksum or signature, recompute from the same content and keep the same operation metadata. For large files, verify size/checksum before retrying and consider upload sessions/resumable protocols.

### Bodies that should not be automatically retried

- An `InputStreamResource` pointing to an already-consumed stream.
- A publisher built from pooled buffers that have already been released.
- A multipart part read from a one-shot device/camera.
- A request body with a timestamp/random nonce regenerated per subscription, changing the fingerprint.
- A signed request whose nonce/timestamp or content hash is no longer valid after waiting.
- A large body with no safe way to store/spool while the API lacks resumable upload.

**Replayable body and idempotent operation are two independent conditions.** Both are required before automatically resending a request that has a body.


## 9. Which HTTP statuses can be retried?

Status codes help classify responses, but **do not alone determine** whether an operation can be safely repeated. You must combine method/endpoint semantics, attempt outcome, body replayability, retry budget, and upstream contract.

| Status | Meaning | Reference policy |
| --- | --- | --- |
| `408 Request Timeout` | Server did not receive the complete request within the wait time | May retry idempotent requests; for non-idempotent ones, must know request was not applied or have an idempotency key |
| `425 Too Early` | Server refuses to process a request that might have been sent prematurely via TLS early data | May retry per protocol/transport guidance, avoiding duplicate side effects |
| `429 Too Many Requests` | Client sent too many requests within a time window | May retry after allowed wait time, honoring `Retry-After` and load limits |
| `500 Internal Server Error` | Server encountered internal error | Do not automatically assume transient; side effect may have committed |
| `502 Bad Gateway` | Gateway received invalid response from upstream | May retry if endpoint is idempotent and failure is likely temporary |
| `503 Service Unavailable` | Server temporarily unavailable/overloaded/maintenance | May retry after backoff or `Retry-After`; avoid creating a retry storm |
| `504 Gateway Timeout` | Gateway did not receive upstream response in time | Upstream outcome may be UNKNOWN; for write commands, requires idempotency/reconciliation |
| `409 Conflict` | Request conflicts with current state | Do not blindly retry the same request; read state/resolve conflict |
| `412 Precondition Failed` | `If-Match`/precondition no longer holds | Read new ETag/version and re-decide |
| `401 Unauthorized` | Missing/invalid credentials or expired token | May refresh token once per contract, then resend if request is replayable |
| `403 Forbidden` | Not authorized | Do not retry repeatedly |
| `404 Not Found` | Resource/route not found per contract | Usually do not retry; some eventual-consistency systems require a custom policy |
| `413 Content Too Large` | Request body exceeds limit | Do not retry with same body |
| `400/422` | Invalid request or validation failure | Fix payload/contract before resending |

This is a reference policy, not a mandatory retry list in HTTP. RFC 9110 allows certain statuses such as 408/503 to accompany retry guidance; RFC 6585 defines 429. An API may specify which statuses are temporary and which guarantee no side effects.

### Why isn't 500 always retryable?

The server might commit successfully and then fail while serializing the response, writing logs, publishing an event, or calling a subsequent dependency. The client receives 500, yet the business transaction may have partially completed. Only retry when the operation is idempotent or has a dedup/operation-status contract; otherwise, 500 may need to transition to UNKNOWN and be reconciled.

### 401 token refresh is not infinite retry

An interceptor/authenticator can refresh the token upon receiving 401 and resend the request **once**. However, you must prevent loops if the new token is still rejected, prevent mass concurrent refreshes, and ensure the body is replayable. If token refresh fails or the response is 403, propagate the authentication error to the caller per contract.

## 10. Per-request retry decision algorithm

A good policy should decide **before sending the request** which category the request belongs to, and only then evaluate attempt-specific failures.

```mermaid
flowchart TD
    A["Create logical operation"] --> B["Determine endpoint semantics"]
    B --> C{"Idempotent per HTTP + business contract?"}
    C -->|Yes| D["Check body replayability"]
    C -->|No| E{"Server has idempotency/dedup contract?"}
    E -->|No| X["Do not auto-retry"]
    E -->|Yes| D
    D -->|No| X
    D -->|Yes| F["Send attempt"]
    F --> G{"Response / error?"}
    G -->|Complete success| H["Return result"]
    G -->|HTTP response| I["Classify status + headers + contract"]
    G -->|Transport/decode error| J["Classify phase and outcome"]
    I --> K{"Transient error and retryable outcome?"}
    J --> K
    K -->|No| L["Return error or UNKNOWN/reconcile"]
    K -->|Yes| M{"Deadline, attempts, and retry budget remain?"}
    M -->|No| L
    M -->|Yes| N["Backoff + jitter / Retry-After"]
    N --> F
```

### Pre-send checklist

- Identify logical operation ID and endpoint semantics.
- Determine whether the method is idempotent; if not, is there an idempotency key/server dedup?
- Prepare the key **once** and keep it stable across all attempts.
- Verify the body can be recreated with identical content; otherwise disable retries or use a resumable protocol.
- Determine overall deadline, per-attempt timeout, max attempts, and retry budget.
- Identify which statuses/exceptions are retryable; decode/auth/validation errors must not be transient by default.
- Record attempt number, correlation ID, and operation ID for reconciliation.

### Post-attempt checklist

1. Was a complete HTTP response received?
2. If there is a status, does the contract define it as a final rejection, temporary, or an indeterminate outcome?
3. If an I/O error occurred, could the request have reached the server? Did any prior attempt succeed?
4. Can the body be replayed identically to the original?
5. Does the retry still fit within the deadline and budget?
6. Is `Retry-After` or a circuit breaker/bulkhead asking to wait?
7. If not retrying, should the outcome be FAILED, REJECTED, PENDING, or UNKNOWN?

**Do not put all decisions into a generic interceptor** if it does not know endpoint semantics. A client-layer policy can accept operation metadata, but the service/domain layer must decide which commands are repeatable.

## 11. Backoff, jitter, deadline, and retry budget

Immediate retries often worsen overload. When upstream is already slow, multiple clients resending immediately can cause a **retry storm**. A common policy uses exponential backoff with jitter:

```text
baseDelay(n) = min(maxDelay, initialDelay * 2^(n - 1))
fullJitter(n) = random(0, baseDelay(n))

Example:
retry 1 -> random delay in [0, 200 ms]
retry 2 -> random delay in [0, 400 ms]
retry 3 -> random delay in [0, 800 ms]
retry 4 -> random delay in [0, 1600 ms], capped at max
```

In this example, `n` is the retry index, not the total request count. Jitter spreads out retry timestamps across multiple clients, reducing synchronized waves. There are several jitter algorithms (full/equal/decorrelated); pick one and document its semantics explicitly—do not mix formulas when calculating latency.

### Per-attempt timeout vs. overall deadline

Suppose a logical operation has a 5-second deadline, a 2-second per-attempt timeout, and at most two retries. You cannot blindly run all 3 × 2 seconds before returning a result; the overall deadline must stop the operation when remaining time runs out.

```text
Operation deadline: 5.0 s
Attempt 1: 1.2 s
Backoff:    0.2 s
Attempt 2: 2.0 s
Remaining:  1.6 s
Attempt 3:  only run if timeout + cleanup fit remaining deadline
```

An HTTP-layer timeout, a connection pool wait timeout, a response body processing timeout, and a total business timeout are distinct clocks. You must propagate **remaining deadline** down to subsequent dependency calls; do not restart a fresh deadline for each retry.

### Retry budget

In addition to per-request max attempts, the system should have a retry budget at the dependency/instance/tenant level. For example, allow retries up to a small percentage of original requests within a time window; when the budget is depleted, fail fast or use an appropriate fallback.

Limits that typically need coordination:

- Max attempts (explicitly distinguish attempts vs. retries).
- Max elapsed time/overall deadline.
- Max delay/backoff cap.
- Concurrency/bulkhead and bounded queues.
- Per-dependency retry budget.
- Circuit breaker when error rates are high.
- Rate limits and `Retry-After` from upstream.

**Retries are not a substitute for capacity planning.** If the server is persistently overloaded, retrying more requests only adds load. When a circuit breaker opens or the budget runs out, return a clear transient error and let callers retry later under their own policy.

## 12. `Retry-After` and when to retry

Responses can provide the `Retry-After` header in two forms:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
```

```http
HTTP/1.1 429 Too Many Requests
Retry-After: Fri, 11 Dec 2026 10:00:00 GMT
```

Values can be **delay-seconds** or **HTTP-date**. Do not parse only with `Integer.parseInt(...)` because date-time cases will fail. A production parser must:

1. Handle absent or malformed headers.
2. Distinguish non-negative seconds from HTTP-date.
3. Compute wait time from the current clock, accounting for clock skew when using dates.
4. Apply a max delay per the client's deadline/budget.
5. Do not retry before the server-requested time if the policy honors the header.
6. Add controlled jitter where appropriate to avoid many clients retrying at the exact same instant.

If `Retry-After` exceeds the remaining deadline, do not sleep until the deadline expires and then still send; terminate the operation per policy and return the appropriate status. If the header is malformed, use a bounded fallback backoff; do not treat an untrusted upstream header as a license to wait indefinitely.

**Not every 429/503 forces the client to retry.** The header advises *when* if the client chooses to retry; endpoint semantics, idempotency, and budget remain mandatory conditions.

## 13. Avoiding multi-layer retry amplification

A request can be retried at multiple layers:

- HTTP library/transport.
- Spring Cloud LoadBalancer or Feign Retryer.
- Resilience4j retry in the service layer.
- API gateway/service mesh.
- Job queue or upstream caller.

If each layer allows 3 attempts, the total number of requests can multiply rapidly. For instance, four layers each trying 3 times can generate up to `3^4 = 81` attempts to upstream for a single logical operation, depending on how retries are nested.

| Layer | What should it own? | What to avoid |
| --- | --- | --- |
| Transport | Connections, detecting broken sockets, and connector-specific behavior | Retrying without knowing business semantics |
| HTTP client | Basic I/O/status classification and attempt instrumentation | Retrying all exceptions |
| Service/domain | Decisions on idempotency, operation ID, key, and reconciliation | Being unaware of lower-layer retry counts |
| Gateway/service mesh | Failover/routing and infrastructure retry policies | Retrying non-replayable POST/streaming requests |
| Job/workflow | Long-running stateful retries, scheduling, and dedup | Resending a new operation when the old one is UNKNOWN |

Choose **one primary layer** to own the retry policy for a logical operation; lower layers should have limited retries accounted for within the total attempt budget. Propagate operation ID, idempotency key, and deadline across layers.

### Client framework notes

| Client/framework | Mechanisms to check |
| --- | --- |
| JDK `HttpClient` | Check JDK/runtime and transport behavior; do not assume every I/O error auto-retries safely |
| OkHttp | Has connection recovery/retry in certain cases; body replayability and method semantics still matter |
| Apache HttpClient 5 | Has configurable retry strategy/handler; needs policies for methods, exceptions, and responses |
| Spring `RestClient` / `RestTemplate` | Has no automatic business retry policy just for being synchronous; usually needs a wrapper/resilience layer |
| Spring `WebClient` | Reactor `retryWhen` resubscribes to the publisher; must ensure body replayability and overall deadline |
| Spring Cloud OpenFeign | Spring Cloud OpenFeign usually configures `Retryer.NEVER_RETRY` by default; if enabling Retryer or LoadBalancer retries, check total attempts and version semantics |

Do not assume identical behavior across client versions. Inspect actual configuration and test by counting requests arriving at a mock server; avoid enabling retries across Feign, LoadBalancer, and the service layer simultaneously without a combined budget.


## 14. Conditional retry examples with Spring WebClient

Spring `WebClient` uses Reactor Publishers. `retryWhen(...)` resubscribes to the source publisher, which can issue a new HTTP request. Therefore, you must **filter exceptions/statuses** and ensure the request body is replayable.

### Example A: read-only GET product with bounded retries

```java
import java.net.ConnectException;
import java.net.NoRouteToHostException;
import java.net.SocketTimeoutException;
import java.time.Duration;

import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

record ProductDto(String id, String name) {}

final class ProductGateway {
    private final WebClient client;

    ProductGateway(WebClient client) {
        this.client = client;
    }

    Mono<ProductDto> findProduct(String id) {
        return client.get()
                .uri("/v1/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductDto.class)
                .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                        .maxBackoff(Duration.ofSeconds(2))
                        .jitter(0.5)
                        .filter(this::isRetryableReadFailure)
                        .onRetryExhaustedThrow(
                                (spec, signal) -> signal.failure()))
                .timeout(Duration.ofSeconds(5));
    }

    private boolean isRetryableReadFailure(Throwable error) {
        if (error instanceof WebClientResponseException response) {
            int status = response.getStatusCode().value();
            return status == 408 || status == 429
                    || status == 502 || status == 503 || status == 504;
        }

        return hasCause(error, ConnectException.class)
                || hasCause(error, SocketTimeoutException.class)
                || hasCause(error, NoRouteToHostException.class);
    }

    private boolean hasCause(Throwable error,
                              Class<? extends Throwable> expected) {
        for (Throwable current = error;
             current != null && current.getCause() != current;
             current = current.getCause()) {
            if (expected.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

Here `Retry.backoff(2, ...)` allows at most **two retries after the initial attempt**. `timeout(...)` sets a deadline for the entire publisher, covering attempts and backoffs in the pipeline. Connect/response timeouts on the connector still need separate configuration.

The example only retries certain connection/status errors on GET. It intentionally **does not** retry JSON decode errors, 400/401/403/404/409/412, SSL handshake/certificate errors, cancellation, or arbitrary `IOException`s. A failed DNS lookup should only be retried if the classifier knows it is a transient resolver failure; NXDOMAIN from a misspelled name will not be fixed by sending repeatedly.

This sample does not yet read `Retry-After`. For production, add a custom delay generator to handle delay-seconds/HTTP-date and a retry budget. Status 500 should only be added to the allowlist when the upstream contract confirms it is a transient error and the request has safe semantics.

### Example B: POST create order with a stable key

Only use retry for POST if the server implements an idempotency key matching the contract in section 6:

```java
import java.net.ConnectException;
import java.net.NoRouteToHostException;
import java.net.SocketTimeoutException;
import java.time.Duration;

import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

record OrderCommand(String customerId, String sku, int quantity) {}
record OrderResult(String orderId, String status) {}

final class OrderGateway {
    private final WebClient client;

    OrderGateway(WebClient client) {
        this.client = client;
    }

    Mono<OrderResult> createOrder(
            OrderCommand command, String persistedIdempotencyKey) {

        // Key was generated/persisted at the logical operation boundary.
        // Same key + same command are used across all subscriptions.
        return Mono.defer(() -> client.post()
                .uri("/v1/orders")
                .header("Idempotency-Key", persistedIdempotencyKey)
                .bodyValue(command)
                .retrieve()
                .bodyToMono(OrderResult.class))
            .retryWhen(Retry.backoff(2, Duration.ofMillis(250))
                    .maxBackoff(Duration.ofSeconds(2))
                    .jitter(0.5)
                    .filter(this::isRetryableWithKey)
                    .onRetryExhaustedThrow(
                            (spec, signal) -> signal.failure()))
            .timeout(Duration.ofSeconds(6));
    }

    private boolean isRetryableWithKey(Throwable error) {
        if (error instanceof WebClientResponseException response) {
            int status = response.getStatusCode().value();
            return status == 408 || status == 429
                    || status == 502 || status == 503 || status == 504;
        }
        return hasCause(error, ConnectException.class)
                || hasCause(error, SocketTimeoutException.class)
                || hasCause(error, NoRouteToHostException.class);
    }

    private boolean hasCause(Throwable error,
                              Class<? extends Throwable> expected) {
        for (Throwable current = error;
             current != null && current.getCause() != current;
             current = current.getCause()) {
            if (expected.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

This is a structural template, not a complete retry policy for every API. `persistedIdempotencyKey` must stay unchanged for the entire operation; the server must durably store dedup results. `OrderCommand` must be immutable and serialize to the same meaning. For payment commands, add an operation lookup/reconciliation step if the outcome remains UNKNOWN after retries are exhausted.

**Do not copy Example B and enable retries for every POST.** If upstream lacks an idempotency key/dedup contract, remove `retryWhen` for creation operations or redesign the API.

### Do not read the body inside a status handler just to decide on retries

With `retrieve().onStatus(...)`, the status handler should map the error response into an exception carrying necessary metadata (status, Retry-After, remote code) and bound body reading. Avoid reading an unbounded body just to log or classify. If custom response reading is needed, `exchangeToMono(...)` lets the application take responsibility for consuming/releasing the body.

## 15. Testing retries: counting attempts and simulating lost responses

Tests must prove that **the number of HTTP attempts** and **the number of business side effects** are two different numbers. With an idempotent retry, there may be two HTTP requests while the server executes the side effect only once.

### Testing GET: 503 then 200

Use MockWebServer to enqueue a transient error response followed by a success response. Assert that the client retries the exact expected number of times and returns the final result. Use a timeout wide enough to cover backoff; avoid overly tight timing assertions because schedulers/CI introduce jitter.

### Testing POST: server commits then closes connection

A test server can simulate:

1. Receiving POST with key K and payload P.
2. On the first call, recording the operation/result in a simulated store, incrementing the side-effect counter, and closing the socket before returning a response.
3. Client receives no response and retries with the same K/P.
4. Server finds K, fingerprint matches P, and returns the stored result.
5. Assert the server executed the side effect only once despite receiving two HTTP requests.

Illustrative dispatcher with OkHttp MockWebServer 4.x:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;

record StoredResult(String requestBody, String responseBody) {}

AtomicInteger sideEffects = new AtomicInteger();
ConcurrentHashMap<String, StoredResult> idempotencyStore =
        new ConcurrentHashMap<>();

Dispatcher dispatcher = new Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        String key = request.getHeader("Idempotency-Key");
        String body = request.getBody().readUtf8();

        if (key == null) {
            return new MockResponse().setResponseCode(400);
        }

        StoredResult existing = idempotencyStore.get(key);

        if (existing == null) {
            StoredResult created = new StoredResult(
                    body, "{\"orderId\":\"order-42\",\"status\":\"CREATED\"}");
            existing = idempotencyStore.putIfAbsent(key, created);

            if (existing == null) {
                sideEffects.incrementAndGet();
                // Simulate server processing the request but losing the response.
                return new MockResponse()
                        .setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST);
            }
        }

        if (!existing.requestBody().equals(body)) {
            return new MockResponse()
                    .setResponseCode(409)
                    .setBody("{\"code\":\"IDEMPOTENCY_KEY_REUSED\"}");
        }

        return new MockResponse()
                .setResponseCode(201)
                .addHeader("Content-Type", "application/json")
                .setBody(existing.responseBody());
    }
};
```

This dispatcher simulates a **simple serialized server** to explain the concept; it is not a production-safe idempotency implementation for concurrent duplicates, crash recovery, or database transactions. In a real server, key reservation, `IN_PROGRESS` handling, side-effect commit, and response persistence must be synchronized/atomic per contract.

The final test should assert:

| Assertion | Expected outcome |
| --- | --- |
| Number of POST requests received by server | 2 |
| Number of order creation side effects | 1 |
| Idempotency key of both requests | Identical |
| Request body of both calls | Identical per fingerprint |
| Response after retry | Returns stored order ID/result |
| Retrying same key with different payload | HTTP 409/contract conflict |
| Concurrent requests with same key | Only one side effect; other request receives in-progress/result |

### Broader test matrix

| Scenario | What to verify |
| --- | --- |
| GET 503 then 200 | Retries exact attempt count, final response returned |
| GET 404 | No retry |
| GET 429 with Retry-After | Delay obeys header within deadline |
| PUT same URI/body | Final server state unchanged after retry |
| Repeated DELETE | Does not accidentally delete a newly created resource reusing the same ID |
| POST without idempotency key, lost response | No automatic retry |
| POST same key/body, response lost after commit | Retry does not multiply side effects |
| Same key with different body | Server rejects per contract |
| Two concurrent POSTs with same key | Only one side effect; other receives in-progress/result |
| One-shot InputStream body | Retry blocked or body properly reopened |
| Replayable file upload | Bytes/checksum identical across all attempts |
| HTTP 412 | Re-read version, do not blindly retry original request |
| Overall timeout expires | Stop retrying, do not exceed deadline |
| Circuit breaker open/retry budget exhausted | Do not issue more requests |
| Multi-layer retries | Total attempts stay within configured budget |
| Server commits then response body truncated | Operation transitions to UNKNOWN/reconcile, no false success |

## 16. Practical scenario: payment that could be sent twice

An ordering application sends:

```http
POST /v1/payments
Content-Type: application/json

{"orderId":"order-42","amount":"129000","currency":"VND"}
```

The payment service receives the request and charges the account successfully, but the gateway closes the connection before the response returns to the client. The client times out. The development team proposes retrying three times with exponential backoff.

### Assessment

- The POST method is not inherently idempotent.
- The server may have committed the payment on the first call.
- Retrying three times with new keys could create three additional payments.
- Relying only on HTTP 504/timeout does not prove the transaction failed.
- The JSON body is replayable, but that **does not make the operation idempotent**.
- If the payment API supports an idempotency key and durable dedup, retrying with the same key/body can be safe per contract.
- If not, the client must query transaction status or move to UNKNOWN for reconciliation.

### Appropriate design

1. Generate the operation ID and idempotency key **once** before sending the payment.
2. Persist the key and payload fingerprint durably enough so client process restarts do not spawn a new operation.
3. Send POST with the same key for every attempt belonging to the operation.
4. Payment service atomically reserves the key, performs the charge exactly once, and stores the transaction/result.
5. If a duplicate request arrives while the operation is processing, return PENDING/IN_PROGRESS per contract.
6. If the response is lost, the client queries the operation by ID/key first or retries with the same key if the server permits.
7. Only conclude CONFIRMED_SUCCESS upon receiving a reliable result/lookup; if indeterminate, keep UNKNOWN and proceed with reconciliation.
8. Do not let gateway, Feign, HTTP client, and service layer each retry three times without a total attempt budget.

### Self-check questions

1. How does idempotent differ from safe?
2. Why can DELETE return 204 the first time and 404 the second time while remaining idempotent?
3. Under what circumstances can a POST search be safely retried?
4. Why is a PATCH appending an item usually non-idempotent?
5. Is a PUT that sends an email on every call still idempotent under a business contract?
6. What does a timeout after server commit tell the client?
7. Should an idempotency key be generated per HTTP attempt or per logical operation?
8. Why does the server need to store a payload fingerprint alongside the key?
9. Can a request with a one-shot body be retried even if the method is idempotent?
10. Why do 500/504 not prove the server rolled back?
11. How should a 412 returned by `If-Match` be handled?
12. What formats can `Retry-After` take?
13. Why can retries across multiple layers amplify load?
14. Does `bodyToMono(...).retryWhen(...)` resend the request, and under what conditions?
15. When should an outcome be UNKNOWN rather than FAILED?

**Hints:** (1) Safe requests no state change; idempotent allows changes while repeating the same effect. (2) Different responses, same final state. (3) Contract guarantees no side effects and body is replayable. (4) Each append may add a duplicate. (5) No, if the email is a side effect meant to happen once. (6) Cannot be sure if the response is lost. (7) Per logical operation. (8) Prevents the same key from being used for a different payload. (9) No, the body must be replayable. (10) The server may commit before failing to send the response. (11) Read the new version/state and decide again. (12) Delay-seconds or HTTP-date. (13) Attempts multiply across layers. (14) Reactor resubscribes to the publisher; requires a policy and replayable body. (15) When the request may have been executed by the server but the client lacks proof of the outcome.

## 17. Safe retry implementation checklist

- [ ] Distinguish safe, idempotent, and cacheable; do not use them interchangeably.
- [ ] Evaluate the **specific request and endpoint contract**, not just the HTTP method.
- [ ] Identify business side effects, including events, emails, audits, payments, and downstream calls.
- [ ] Distinguish pre-send failures from failures after the request may have reached the server.
- [ ] For non-idempotent POST/PATCH, retry only with an idempotency/dedup contract or proof the request was not applied.
- [ ] Generate the idempotency key at the logical operation boundary; preserve the same key and payload across all attempts.
- [ ] Server persists key, fingerprint, state, and result durably; handles concurrent duplicates and key retention.
- [ ] Use ETag/If-Match/version to prevent lost updates; do not blindly retry 412.
- [ ] Verify body replayability; reopen files/streams and recreate publishers when needed.
- [ ] Retry only transient errors/statuses per allowlist and contract; do not retry validation, auth, or decode errors indefinitely.
- [ ] Parse `Retry-After` properly for both delay-seconds and HTTP-date; bound by deadline.
- [ ] Use exponential backoff, jitter, attempt cap, overall deadline, and retry budget.
- [ ] Choose one primary layer to coordinate retries; account for transport, Feign, LoadBalancer, gateway, and workflow.
- [ ] Log attempt number, operation ID, correlation ID, and outcome; do not log tokens/PII.
- [ ] Test server commit followed by lost response, identical key/body, concurrent duplicates, and key reuse with a different payload.
- [ ] When an outcome cannot be confirmed, keep UNKNOWN and reconcile rather than declaring FAILED or sending a new operation.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — safe methods, idempotent methods, method semantics, status codes, and `Retry-After`.
- [RFC 9333 — The Idempotency-Key HTTP Header Field](https://www.rfc-editor.org/rfc/rfc9333) — format and semantics of the idempotency key header.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — HTTP 429 Too Many Requests.
- [RFC 8470 — Using Early Data in HTTP](https://www.rfc-editor.org/rfc/rfc8470) — HTTP 425 Too Early and handling requests in TLS early data.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789) — PATCH and atomic application requirements for patch documents.
- [RFC 9110 — Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110#section-13) — validators, `If-Match`, `If-None-Match`, and preconditions.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — HTTP response handling and reactive client pipeline.
- [Project Reactor — Retry](https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html) — retry specification and backoff.
- [Spring Cloud OpenFeign Reference](https://docs.spring.io/spring-cloud-openfeign/reference/) — Feign retryer, client configuration, and load balancing.
- [Resilience4j Retry](https://resilience4j.readme.io/docs/retry) — retry configuration, attempts, and interval functions.
