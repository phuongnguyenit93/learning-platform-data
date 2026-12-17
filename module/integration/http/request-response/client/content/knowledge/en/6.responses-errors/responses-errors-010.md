# Distinguishing no response from an unknown business outcome

An application submits a money transfer request and hits `Read timed out`. The user sees "Unable to reach service," yet the target system **may have already completed the transfer** before the connection dropped. If the client assumes the timeout means failure and submits a brand-new transaction command, the exact same action risks executing twice.

This is the core problem of the **Responses and Errors** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module: designing reliable HTTP clients when communicating with external services—from JDK `HttpClient` and Spring `RestClient`/`WebClient` to timeouts, retries, network failures, logging, and testing. This lesson focuses on the boundary between **what the client observes on the wire** and **what actually occurred in server-side business state**.

> **Key principle:** "No HTTP response received" describes only a client-side observation. It **does not prove** the server never received the request, never processed it, or rolled it back. Without reliable evidence of the final state, classify the outcome as **unknown** and reconcile using an API-supported mechanism.

## 1. Separate three outcome layers before handling errors

When examining an HTTP call, distinguish three layers of truth:

1. **Transport outcome:** could a connection be established, were bytes sent, and was a complete HTTP response received?
2. **HTTP/protocol outcome:** if a response arrived, was the status `201`, `202`, `409`, `500`, or another code; was the body valid?
3. **Business outcome:** was the order created, money transferred, email sent, or is the job still pending?

These layers are related yet **not identical**. An HTTP `201 Created` signals resource creation per contract; `202 Accepted` only means the request was accepted for processing and work may still be incomplete. Conversely, the client might receive no response even though the target system already committed the transaction to its database.

| Client observation | What can be asserted? | What remains inconclusive? |
| --- | --- | --- |
| Received `201` with valid resource ID per contract | Server **reported** creating the resource | Whether follow-up work in other services finished, unless promised by contract |
| Received `202 Accepted` with operation ID | Server **reported** accepting the job | Whether the job ultimately succeeds or fails |
| Received `400`/`422` with validation errors guaranteed by contract to precede mutations | Request was rejected per that contract | Do not extrapolate across all APIs or all `4xx` errors |
| Received `500`/`502`/`503`/`504` | HTTP error response arrived from server/gateway | Whether backend business work committed, rolled back, or is still running |
| Timeout, reset, EOF before a complete response | Client did not receive the expected HTTP outcome | Whether the request reached the server or whether the server committed |
| Read status/headers then lost connection mid-body | Client saw a **partial response** | Whether success confirmation/IDs in the body were complete |
| HTTP `204 No Content` per contract | Server reported success without response content | Not equivalent to "no response" or "client timeout" |

**Application state** can be modeled cleanly by separating:

- **CONFIRMED_SUCCESS:** strong business evidence per contract, e.g., status lookup returns `SUCCEEDED`.
- **CONFIRMED_REJECTED/FAILED:** terminal evidence that the command was rejected or failed without side effects needing reconciliation.
- **PENDING/IN_PROGRESS:** server knows about the command and is processing it; no final outcome yet.
- **UNKNOWN:** insufficient data to confirm success or failure. This is a meaningful business state, not merely a technical error.

These state names are illustrative application designs. Not every HTTP status maps mechanically to one state; always rely on the API contract and independent verification capabilities.

## 2. Why can a "lost response" accompany "business success"?

Suppose system A calls B to transfer 500,000 VND from a source account to a destination account. B commits the transaction and is about to return `201`, when the connection drops while the response is in flight:

```mermaid
sequenceDiagram
    participant A as HTTP client A
    participant B as Service B
    participant DB as Database B
    A->>B: POST /transfers (operationId=op-42)
    B->>DB: Write transaction, commit
    DB-->>B: COMMIT OK
    B--xA: 201 + transferId (response lost)
    Note over A: Timeout / connection reset
    Note over B: Transaction succeeded
```

The exact same client-visible error can arise in a totally different scenario:

```mermaid
sequenceDiagram
    participant A as HTTP client A
    participant B as Service B
    A--xB: POST /transfers (connection lost before reaching B)
    Note over A: Timeout / network error
    Note over B: Request never received
```

In both scenarios, A may see only an `IOException` or timeout. **No generic exception-level detail reliably separates these two histories.** If the network stack proves an attempt never sent any bytes, you can conclude that about *that attempt*; however, read timeouts, resets, disconnects, or cancellations after sending usually leave the business outcome undetermined.

This is an **ambiguous outcome**: A lacks sufficient observation to know whether a commit happened. The solution lies in business contracts, idempotency, operation IDs, and lookup/reconciliation mechanisms—not merely increasing timeouts.

### Distinguish "no HTTP response" from "response without a body"

These two cases are completely different:

```http
HTTP/1.1 204 No Content
Date: Fri, 11 Dec 2026 02:00:00 GMT
```

Here, the client **received an HTTP response** with status `204`. The server explicitly reported success per HTTP semantics even though the response carries no body.

When a socket closes before a complete status line or headers arrive, the client **has no complete HTTP response**. Never turn that into a "synthetic `204`" or default `200` with an empty body.

Likewise, `HTTP 200` with `{}`, `HTTP 200` with `null`, and `HTTP 202` with an operation ID each carry contract-defined semantics. Receiving bytes does not replace verifying status and payload contents.

## 3. Analyzing failures by lifecycle stage

A call can fail at many points:

```mermaid
flowchart TD
    A[Build HTTP request] --> B[DNS / TCP connect / TLS]
    B --> C[Send headers and body]
    C --> D[Server authenticates and processes]
    D --> E[Server writes data or calls other services]
    E --> F[Server sends status, headers, body]
    F --> G[Client reads and interprets response]
    B -. Connection failure .-> U1[Cannot infer all consequences if retries/other routes exist]
    C -. Disconnect .-> U2[Uncertain if server received everything]
    D -. Timeout .-> U3[Server may still be processing]
    E -. Error or timeout .-> U4[Commit may have occurred]
    F -. Response lost .-> U5[Client does not know final state]
    G -. Parse error .-> U6[Response arrived, content unverified]
```

| Stage where failure occurs | Technical examples | Safe inference |
| --- | --- | --- |
| Before connecting to any peer | Unresolvable DNS; TCP connect failed before sending | If certain **no other attempt occurred** and nothing was sent, that attempt never reached the server. Never apply this conclusion to general read timeouts. |
| After connecting, while sending request | Broken pipe, connection reset, write timeout | Part or all of the body may have reached the server; outcome is usually **UNKNOWN**. |
| Server received, actively executing | Request timeout or client cancellation | Server may continue processing after client stops waiting; usually **UNKNOWN/PENDING**. |
| Server committed, response in flight | Read timeout, proxy dropped response | Transaction may have succeeded; **UNKNOWN** until reconciled. |
| Gateway returns `502`/`504` | Proxy got invalid/late response from upstream | Gateway knows upstream failed to respond as expected; **do not conclude upstream did not commit**. |
| Client got status, failed reading body | EOF mid-JSON, oversized content, decode failure | Partial response arrived; outcome may need reconciliation if contract depends on body. |
| Client received HTTP error with valid payload | `409` with existing operation ID | Apply API semantics; look up old request instead of treating as terminal failure. |

Evaluate **the actual protocol, library, and retry policy**. A logical call may span redirects or multiple HTTP attempts; if an earlier attempt was sent, a connect error on the final attempt does not prove the whole logical call never executed.

## 4. HTTP status is not a transaction log

An HTTP status is a protocol signal returned by a server or intermediary. To interpret it accurately, combine status, body, headers, and contract:

| Status | Common meaning | Key notes when assessing business outcome |
| --- | --- | --- |
| `200 OK` | Succeeded per endpoint semantics | If body carries `PENDING`, final outcome is not done; validate schema. |
| `201 Created` | Server reports resource created | Save `Location` or resource ID; understand contract guarantees. |
| `202 Accepted` | Accepted for processing | **Does not commit to successful completion**; requires status endpoint or callback. |
| `204 No Content` | Succeeded, no response content | Still a success response, not a network timeout. |
| `400`/`422` | Invalid request syntax/data or unprocessable per contract | Can be treated as final rejection if API guarantees no side effects; verify via tests. |
| `408 Request Timeout` | Server reports timing out waiting for request | Do not assume business didn't proceed if proxies/retries/side effects exist. |
| `409 Conflict` | State conflict or idempotency-key clash | May return prior operation result or flag payload mismatch on same key; read details. |
| `429 Too Many Requests` | Rate limited | May retry cautiously per `Retry-After` after checking idempotency. |
| `500 Internal Server Error` | Server encountered an error | May have failed **after commit**; do not assume rollback. |
| `502 Bad Gateway` | Gateway received invalid response from upstream | Upstream business outcome may be unknown. |
| `503 Service Unavailable` | Service temporarily unavailable | Bounded retry; do not treat every `503` as proof the request wasn't received. |
| `504 Gateway Timeout` | Gateway did not receive timely upstream response | Upstream may **still be running or have committed**. |

This table covers typical cases. A server may execute extra steps after sending a response, so even `2xx` is evidence only up to **the API's specific commitment**. A reporting API can return `202` after enqueuing a job before generating the report. A payment system can return `200` on a status check with `PROCESSING` in the body. Never interpret all `2xx` responses as "all downstream side effects finished."

**For `5xx` errors**, server implementation details matter too: a handler may commit a database record and then crash while serializing the response or calling a secondary service. Only business ledgers, transaction boundaries, idempotency records, or status APIs confirm the actual outcome.

### Client-side decision flow

```mermaid
flowchart TD
    A[Initiate a logical call] --> B{Valid HTTP response received?}
    B -->|No| C[UNKNOWN: retain operation ID]
    B -->|Yes| D{Does contract give terminal proof?}
    D -->|Terminal success| E[CONFIRMED_SUCCESS]
    D -->|Terminal rejection or failure| F[CONFIRMED_REJECTED/FAILED]
    D -->|Not done, e.g. 202| G[PENDING]
    D -->|Ambiguous, e.g. 504| C
    G --> H[Query status or wait for event]
    C --> H
    H --> I{Terminal state verified?}
    I -->|Yes| E
    I -->|Terminal rejection| F
    I -->|Not yet| G
```

This diagram is a directional guide; it does not imply every endpoint has a lookup API or every timeout permits retries. When no verification channel exists, record `UNKNOWN` and route to a reconciliation process matched to the business risk.

## 5. Operation IDs, idempotency keys, and state reconciliation

When an outcome can be **UNKNOWN**, the client needs a way to ask the server: "How far did command ID X get?" For payments, transfers, orders, or invoicing, practical designs typically include:

1. **Generate a stable operation ID before sending:** each business intent gets a unique ID, e.g., `op-42`. Persist this ID alongside request state in the calling system.
2. **Send the ID as an idempotency key or in the payload** per server contract. When retrying the same logical call, reuse **the exact same key and business content**.
3. **Server records the request by ID atomically** with deduplication guards. The server must define how concurrent attempts with the same key behave.
4. **Server persists terminal state and replayable outcome:** providing a status API, created resource, or key-based idempotent replay.
5. **Client reconciles on timeout/ambiguous response:** query status before marking complete, failing, or triggering retries.

### Example HTTP contract

Suppose a payment service defines a contract for `Idempotency-Key`:

```http
POST /transfers HTTP/1.1
Host: payments.example
Content-Type: application/json
Idempotency-Key: op-42

{
  "clientOperationId": "op-42",
  "sourceAccount": "A",
  "targetAccount": "B",
  "amount": 500000,
  "currency": "VND"
}
```

If the transaction committed with a final result:

```http
HTTP/1.1 201 Created
Location: /transfers/tr-735
Content-Type: application/json

{
  "operationId": "op-42",
  "transferId": "tr-735",
  "status": "SUCCEEDED"
}
```

If accepted and still processing:

```http
HTTP/1.1 202 Accepted
Location: /operations/op-42
Content-Type: application/json

{
  "operationId": "op-42",
  "status": "PROCESSING"
}
```

The client can query:

```http
GET /operations/op-42 HTTP/1.1
Host: payments.example
Accept: application/json
```

And receive:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-42",
  "status": "SUCCEEDED",
  "transferId": "tr-735"
}
```

This is an **illustrative contract**, not an endpoint or header supported uniformly by every payment API. Lookup formats, key retention TTLs, retry rules, and state values must be confirmed against the real server.

### Idempotency keys must be enforced on the server

Merely adding an `Idempotency-Key` header on the client **does not guarantee** deduplication. The server must commit to how keys are handled—for instance, scoping by tenant + operation ID, storing payload fingerprints and outcomes, and handling:

| Scenario | Server behavior to define |
| --- | --- |
| New key, valid payload | Record operation and execute once under deduplication locks |
| Existing key, same payload, completed | Return stored outcome or point to lookup endpoint without repeating side effects |
| Existing key, same payload, in progress | Return `202`, `409`, or another **contract-defined** status without concurrent duplicate execution |
| Existing key, **different** payload | Reject with conflict; never reuse a key for a distinct business action |
| Key past retention TTL | Contract must clarify replay risk; clients must not assume keys live forever |

For critical data transactions, marking "key processed" and writing the business effect need appropriate **consistency guarantees**—for example, saving the idempotency record and side effect in the same DB transaction when feasible, or using recoverable operation states when side effects span external systems. Recording the key in one place while executing the transfer elsewhere without recovery still risks lost or duplicated outcomes.

Concurrent races—two requests with the same key arriving **simultaneously**, not just sequentially—must also be handled. A unique constraint/atomic claim plus state machine can grant execution ownership while competing attempts read back the result or receive an in-progress status.

### UNKNOWN is not FAILED

A client-side state machine can look like this:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> SENT: Send request
    SENT --> SUCCEEDED: Terminal success proof
    SENT --> REJECTED: Terminal rejection per contract
    SENT --> PENDING: 202 / processing
    SENT --> UNKNOWN: Timeout / lost response / ambiguous error
    PENDING --> SUCCEEDED: Terminal success state
    PENDING --> REJECTED: Terminal failure state
    UNKNOWN --> PENDING: Lookup shows processing
    UNKNOWN --> SUCCEEDED: Lookup confirms success
    UNKNOWN --> REJECTED: Lookup confirms not executed
    UNKNOWN --> MANUAL_REVIEW: Reconciliation deadline exceeded
    PENDING --> MANUAL_REVIEW: Reconciliation deadline exceeded
    SUCCEEDED --> [*]
    REJECTED --> [*]
    MANUAL_REVIEW --> [*]
```

If the status API returns `404 Not Found`, **it is not guaranteed the operation never ran**: data might not be replicated yet, the wrong identifier may have been queried, the record may have expired, or the status system may be lagging. Treat `404` as proof of "never received" only when the server **guarantees strong consistency and sufficient retention scope** for that conclusion.

For potentially long-lived tasks, record reconciliation deadlines, alert thresholds, and manual review triggers. Never delete an `UNKNOWN` record merely because an HTTP attempt timed out.

## 6. Retries must consider both business semantics and time budgets

A retry can recover from a transient glitch, yet also increases the risk of duplicate execution. Separate **one HTTP attempt** from **one logical operation**:

- `operationId`/idempotency key stays constant across all attempts of one logical operation.
- `attemptId` or technical request IDs can differ per attempt to assist log and trace debugging.
- Retries require bounded attempt counts, an overall deadline, backoff, and jitter.
- Every retry reuses **the exact same business payload** if the key represents that payload.

| Request type | Safe to retry when outcome is unknown? | Conditions |
| --- | --- | --- |
| Pure query `GET` | Usually yes on transient errors | Cap retries; avoid traffic storms |
| Full-state `PUT` | Idempotent per HTTP semantics | Contract and side effects must align; guard concurrent updates |
| `DELETE` | Idempotent per HTTP semantics | Second call may return `404`; check business semantics and responses |
| `POST` creating payment/order | No blind retries when UNKNOWN | Must have server-supported idempotency/status lookup |
| `PATCH` | Not idempotent by default | Inspect patch format, side effects, and version/ETag |
| Retry after `429`/`503` | Consider if safe | Honor `Retry-After` if present, staying within deadline and load limits |

Real HTTP calls still produce secondary side effects like logs and metrics; "idempotent" refers to **the intended effect on resource state** per semantics, not that every server byte or counter stays untouched.

Incorrect example:

```text
Attempt 1: POST /transfers, key=op-42 -> read timeout
Attempt 2: POST /transfers, key=op-43 -> 201 Created
Client: reports success
Actual result: transfers from both attempt 1 and attempt 2 may exist
```

Controlled example:

```text
Attempt 1: POST /transfers, key=op-42 -> read timeout
Client: saves UNKNOWN and calls GET /operations/op-42
If SUCCEEDED: return prior result, do not resend
If PROCESSING: wait/poll further
If server confirms safe to retry: POST same key=op-42, same payload
If unverifiable: keep UNKNOWN and route to reconciliation
```

If the server itself guarantees idempotent replay and the contract states so clearly, the client may retry directly with **the same key** after a timeout without looking up before every attempt. Without that guarantee, lookup/reconciliation is safer. Use backoff with jitter so clients do not stampede together after a dependency outage.

### Timeouts and request cancellation are not rollbacks

Types of timeouts:

| Timeout type | Observation | Likelihood of business outcome |
| --- | --- | --- |
| **Connect timeout** | Connection not established within limit | Can prove this attempt never reached the server if certain no other attempt ran |
| **Write timeout / send error** | Content not fully sent from client perspective | Server may have received all or part; UNKNOWN without other proof |
| **Response/read timeout** | Data/response not received in time | Server may be processing or already committed; usually UNKNOWN |
| **Overall deadline** | Total logical-call time budget expired | May span multiple attempts; reconcile all dispatched attempts |
| **Cancellation** | Client stops waiting or closes publisher/connection | Does not automatically cancel server-side work |

Suppose total budget is 4 seconds and the first attempt used 3 seconds. Do not launch 3 more retries of 4 seconds each and claim to honor the deadline. Compute **remaining time** for each attempt; status-verification steps also need deadlines, though they can continue via an independent reconciliation job after the user request ends.

An HTTP request from A to B can also cause B to call C. A cancelling the request does not guarantee B can cancel work in C, especially once C has committed. Only **explicitly designed** compensation or business-cancellation workflows can undo or stop side effects, and even compensation can fail.

## 7. JDK `HttpClient` example: separating HTTP status from transport exceptions

JDK `HttpClient.send(...)` returns an `HttpResponse` whenever a valid HTTP response arrives, including statuses `400` or `500`. A `5xx` status **does not raise `IOException` on its own**. Conversely, DNS, connect, timeout, reset, or body-read failures throw `IOException` and its subtypes; none of these proves a transaction rolled back.

Minimal Java 17+ example (using standard `record` and `switch`):

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

enum OutcomeKind {
    CONFIRMED, PENDING, REJECTED, UNKNOWN
}

record AttemptDecision(OutcomeKind kind, Integer httpStatus, String operationId) {}

public final class TransferGateway {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public AttemptDecision createTransfer(
            String operationId, String jsonPayload)
            throws InterruptedException {

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://payments.example/transfers"))
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", operationId)
                .timeout(Duration.ofSeconds(4))
                .POST(HttpRequest.BodyPublishers.ofString(
                        jsonPayload, StandardCharsets.UTF_8))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            int code = response.statusCode();

            // ONLY apply if the API contract guarantees these semantics.
            if (code == 201) {
                return new AttemptDecision(OutcomeKind.CONFIRMED, code, operationId);
            }
            if (code == 202) {
                return new AttemptDecision(OutcomeKind.PENDING, code, operationId);
            }
            if (code == 400 || code == 422) {
                return new AttemptDecision(OutcomeKind.REJECTED, code, operationId);
            }

            // 409, 429, 5xx, unknown status, ...
            // Read body/headers and reconcile per contract.
            return new AttemptDecision(OutcomeKind.UNKNOWN, code, operationId);
        } catch (IOException networkOrReadError) {
            // Unknown whether server processed or committed.
            // Record cause for observability, without forcing FAILED.
            return new AttemptDecision(OutcomeKind.UNKNOWN, null, operationId);
        }
        // InterruptedException propagates to caller instead of being swallowed.
    }
}
```

This illustrative code assumes `201` and validation codes are guaranteed by the server as commented. In real apps, parse and verify the response body, operation ID, amount, currency, and terminal state; never inspect `201` alone while ignoring critical response data.

For `InterruptedException`, upper-layer callers can propagate it or restore the interrupt flag if catching:

```java
try {
    AttemptDecision result = gateway.createTransfer(
            "op-42", jsonPayload);
    // Forward CONFIRMED/PENDING/UNKNOWN per application contract.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Record UNKNOWN for an operation that may have been dispatched.
    throw interrupted;
}
```

Here, `gateway` and `jsonPayload` are pre-prepared variables; `UNKNOWN` state must be persisted durably for reconciliation, not just logged and lost if the process restarts.

Failure-type notes:

- `HttpConnectTimeoutException` concerns connection setup; `HttpTimeoutException` is the broader JDK HTTP timeout, both extending `IOException`. Catch them specifically to **tag the phase** when evidence warrants it.
- `IOException` does not say how many bytes reached the server; a request may drop after the server committed.
- `HttpRequest.timeout(...)` and `HttpClient.connectTimeout(...)` enforce JDK wait bounds; they do not replace a multi-step business deadline.
- With streaming bodies, failures can occur **after headers/status arrive**; final outcome is confirmed only once contract-required data has been read.
- Reuse a long-lived `HttpClient` for connection pooling; instantiating a new client on retry does not resolve business uncertainty.

**The pattern above intentionally performs no auto-retry.** A dedicated retry/reconciliation component must reuse the same `operationId`, persist state durably, and enforce limits to avoid duplicate commands.

## 8. Spring `RestClient`: HTTP errors with response differ from network access errors

Spring `RestClient` (Spring Framework 6.1+) provides a synchronous HTTP API. With default `retrieve()` calls, `4xx`/`5xx` responses turn into `RestClientResponseException` or a subclass, while network/timeout failures in the request factory surface as `ResourceAccessException`. Still, **exception type is a transport diagnostic aid, not an automatic business verdict**.

Illustrative framework:

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

record TransferDto(
        String clientOperationId, String sourceAccount,
        String targetAccount, long amount, String currency) {}

RestClient restClient = RestClient.builder()
        .baseUrl("https://payments.example")
        // Configure timeouts/pooling on the actual requestFactory.
        .build();

String operationId = "op-42";
TransferDto dto = new TransferDto(
        operationId, "A", "B", 500_000, "VND");

try {
    ResponseEntity<String> response = restClient.post()
            .uri("/transfers")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", operationId)
            .body(dto)
            .retrieve()
            .toEntity(String.class);

    // HTTP response exists. Check both status and business content.
    int status = response.getStatusCode().value();
    // E.g. 201: verify operationId, transferId, status=SUCCEEDED.
    // E.g. 202: persist PENDING and track operation.
} catch (RestClientResponseException httpError) {
    int status = httpError.getStatusCode().value();

    // Server/proxy returned an HTTP error status.
    // 400/422 may be REJECTED if guaranteed by contract.
    // 409, 500, 502, 503, 504... inspect body/headers and reconcile.
} catch (ResourceAccessException transportError) {
    // Usually I/O error such as connect/timeout/reset.
    // Save UNKNOWN state; use operationId to reconcile.
}
```

This illustrates error layering; variables and state transitions must connect to your actual transaction store. Never return `FAILED` immediately inside `catch (ResourceAccessException)`. Even when `RestClientResponseException` carries `500`, the server may have committed prior to crashing.

To handle every status directly without default exception throwing, use `exchange(...)`:

```java
int status = restClient.post()
        .uri("/transfers")
        .contentType(MediaType.APPLICATION_JSON)
        .header("Idempotency-Key", operationId)
        .body(dto)
        .exchange((request, response) ->
                response.getStatusCode().value());

// exchange() bypasses retrieve()'s default status handling.
// Therefore the application must classify statuses per contract.
```

In this snippet the callback only reads the status; real code must read/close the response body per contract so error codes and IDs are not missed. If a server returns `200` with a business-error body, the client still needs to parse the body; status alone is not enough.

**Timeout note:** Spring `RestClient` may run atop JDK transport, Apache HttpComponents, or another request factory. Connect/read/pool timeouts must be configured on the actual transport; wrapping calls in `try/catch` does not give requests a bounded deadline.

## 9. Spring `WebClient`: separating HTTP responses, transport errors, and cancellation

`WebClient` uses Reactor to represent asynchronous calls. With `retrieve()`, `4xx`/`5xx` produces `WebClientResponseException` (or subclasses) by default, whereas I/O failures with no response commonly appear as `WebClientRequestException`. With `exchangeToMono(...)`, application code interprets status and handles the body directly.

Cautious classification pattern with `exchangeToMono`:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

// Reuses OutcomeKind and AttemptDecision defined in Section 7.
WebClient webClient = WebClient.builder()
        .baseUrl("https://payments.example")
        .build();

String operationId = "op-42";
TransferDto dto = new TransferDto(
        operationId, "A", "B", 500_000, "VND");

Mono<AttemptDecision> decision = webClient.post()
        .uri("/transfers")
        .contentType(MediaType.APPLICATION_JSON)
        .header("Idempotency-Key", operationId)
        .bodyValue(dto)
        .exchangeToMono(response -> {
            int status = response.statusCode().value();

            // Release unused body in this illustrative snippet.
            // In production, parse/verify body before CONFIRMED.
            OutcomeKind kind = switch (status) {
                case 201 -> OutcomeKind.CONFIRMED;
                case 202 -> OutcomeKind.PENDING;
                case 400, 422 -> OutcomeKind.REJECTED;
                default -> OutcomeKind.UNKNOWN;
            };
            return response.releaseBody()
                    .thenReturn(new AttemptDecision(
                            kind, status, operationId));
        })
        .timeout(Duration.ofSeconds(4))
        .onErrorResume(WebClientRequestException.class,
                error -> Mono.just(new AttemptDecision(
                        OutcomeKind.UNKNOWN, null, operationId)))
        .onErrorResume(TimeoutException.class,
                error -> Mono.just(new AttemptDecision(
                        OutcomeKind.UNKNOWN, null, operationId)));
```

This snippet shares Section 7's assumptions about status semantics. Other errors while reading/decoding bodies must also be handled without accidentally turning them into `REJECTED`. `response.releaseBody()` is suitable only when the body is unneeded; for real payments, decode and verify the response before confirming success.

Key operational notes for `WebClient`:

- `Mono` is typically **lazy**: requests start only on subscription. Using `retryWhen(...)` or re-subscribing can dispatch extra HTTP attempts, so preserve the same idempotency key across attempts.
- `Mono.timeout(...)` bounds reactive response time; Reactor Netty or other connectors still need explicit connect/response/pool acquisition timeouts.
- Cancelling a subscription stops the client from waiting/reading, **without rolling back server-side actions**.
- `onErrorResume(...)` is for technical fallbacks; returning a business "payment failed" response when state is unknown is wrong. Route `UNKNOWN` into proper storage/tracking.
- Never use `subscribe()` to "fire and forget" a critical command without durable state persistence and explicit error handling.
- Never call `block()` on a Netty event loop; that risks exhausting threads without resolving unknown state.

For debugging, separate `retrieve()` HTTP-response exceptions from no-response request exceptions, logging status when present. **No exception thrown** still does not guarantee final completion: `202` may indicate pending work, and `200` may carry `PROCESSING` per contract.

## 10. Designing a durable result model and reconciliation workflow

To stop different code layers from interpreting timeouts inconsistently, define **an explicit result model** at the HTTP client/gateway boundary. Example:

| Field | Meaning |
| --- | --- |
| `operationId` | Stable business identifier of the logical call |
| `attemptId` / `attemptNumber` | Per-attempt identifier for log correlation |
| `transportStatus` | Whether a complete HTTP response arrived, or the connection error type |
| `httpStatus` | Status if received; null if no valid response arrived |
| `businessStatus` | `CONFIRMED_SUCCESS`, `REJECTED`, `PENDING`, or `UNKNOWN` |
| `remoteResourceId` | Server-assigned resource ID, used only after verification |
| `retryAfter` / `nextCheckAt` | When retry/lookup is permitted per contract |
| `correlationId` / `traceId` | Links logs across client, gateway, broker, and server |
| `lastFailureCategory` | Cause category: connect, write, response, timeout, parse, 5xx, etc. |

These are suggested properties for a result record, not fields all returned inside HTTP responses. Some live on the client side while others arrive from the server.

### Recommended flow for operations with critical side effects

```mermaid
sequenceDiagram
    participant U as Application/user
    participant A as Client API/Gateway
    participant DB as State DB A
    participant B as Target service
    U->>A: Create payment command
    A->>DB: Save operationId=op-42, CREATED
    A->>B: POST with Idempotency-Key=op-42
    B--xA: Lost response / timeout
    A->>DB: Transition UNKNOWN, record attempt and cause
    A-->>U: Verifying status, return operationId
    A->>B: GET /operations/op-42
    alt Server confirms SUCCEEDED
        B-->>A: 200 SUCCEEDED + transferId
        A->>DB: Transition CONFIRMED_SUCCESS
    else Server reports PROCESSING
        B-->>A: 200 PROCESSING
        A->>DB: Transition PENDING, schedule next check
    else Unable to verify yet
        B-->>A: 503 or inconclusive state
        A->>DB: Keep UNKNOWN, reconcile later
    end
```

Because the user's HTTP request may end before reconciliation finishes, operation state must **be persisted durably**. Never rely solely on an in-memory variable or ephemeral `CompletableFuture` to remember unknown operations. Use a scheduler, job queue, or outbox to re-check within deadlines and retry policies.

**Never generate a new operation ID** just because a user clicks submit again while the operation is `UNKNOWN`. Let users inspect the existing command's status or explicitly confirm creating a separate transaction. On payment screens, display "Verifying transaction" or "Outcome unconfirmed; please check status" instead of "Payment failed" when evidence is lacking.

### Limitations and manual handling cases

An API lacking idempotency keys, status lookups, and durable resource IDs leaves the client **unable to guarantee** "exactly-once execution" after timeouts. That may require negotiating a new partner contract, reconciling via business keys, or running manual checks. Increasing retries or enlarging connection pools cannot fix that gap.

Once the server's idempotency-key TTL expires, retrying can trigger a new execution. Clients must know that retention window and **never assume keys persist forever**. If state lookup returns `404`, do not immediately recreate the transaction without understanding consistency and retention guarantees.

For multi-service workflows (transferring money, updating an order, sending notification), a transfer's final success does not prove the confirmation email went out. Track status **per business effect** and drive follow-up steps via outboxes, job states, or compensation where needed.

## 11. Observability to pinpoint where failures occur and detect missing states

If logs say only "HTTP request failed" or "timeout," operators cannot tell what happened. Instrument at **two parallel levels**:

1. **HTTP attempt:** connection path, send/read timings, status if present, timeouts, resets, retries, route, connection pool.
2. **Logical operation:** operation ID, durable state, attempt count, last reconciliation time, verified business outcome.

| Metric or log field | What to measure/log | Purpose |
| --- | --- | --- |
| `operationId` | Stable ID across attempts | Group all attempts into one business command |
| `attemptId`, `attemptNumber` | Unique ID per dispatched request | Distinguish retries, redirects, or duplicates |
| `traceId`, `spanId` | Per system tracing standard | Trace across client, proxy, server, and sub-services |
| HTTP method, route template | E.g. `POST /transfers` | Diagnose endpoints without high metric cardinality |
| `httpStatus` if present | Separate HTTP error responses from transport exceptions | Avoid mislabeling 504 as "no response" |
| I/O error category | connect, write, read, reset, timeout, parse | Understand observed stage without inferring rollback |
| Latency and deadline | Connect, pool acquire, response, total duration | Spot bottlenecks and budget retries properly |
| Current outcome | `PENDING`/`UNKNOWN`/`CONFIRMED_SUCCESS`/`REJECTED` | Measure reconciliation health and prevent forgotten operations |
| UNKNOWN operation age | Time since last observation | Alert when reconciliation is overdue |
| Attempts per operation | Retry distribution and exhaustion rate | Detect retry storms or infinite loops |

**Never use operation ID as a metric label** because unbounded values overload monitoring systems. Put IDs in access-controlled logs/traces; aggregate metrics by service, route template, error category, and outcome.

With OpenTelemetry or W3C Trace Context, propagate trace context via HTTP headers (e.g., `traceparent`) safely; technical traces do not replace business operation IDs. A successful HTTP client span only shows the transport step met instrumentation criteria, not that business work completed.

**Protect sensitive data:** never log full tokens, `Authorization`, cookies, account numbers, or payment payloads. Log idempotency keys only if permitted by data policy; if keys contain sensitive data, use internal IDs or masked values. Whenever a user queries an operation's status, verify ownership/authorization instead of exposing results solely by operation ID.

### Recognizing failure patterns

- **Rising `connect timeout`, upstream sees no attempts:** likely DNS, network, proxy, or connection failure—yet verify other attempts of the same operation.
- **Rising `response timeout`, server logs show commits:** matches "business succeeded, response delayed/lost"; run reconciliation.
- **Rising `504` from gateway:** HTTP error response exists, yet upstream may still be running. Inspect gateway and server latency to locate the root cause.
- **Rising retries and duplicate transactions:** check whether retries reuse the same key, whether server dedup is atomic, and whether TTL is long enough.
- **Many operations stuck in `UNKNOWN`:** missing status lookup, broken reconciliation scheduler, overly short server retention, or non-durable state storage.
- **Circuit breaker open:** sheds/reduces new attempts, but does not resolve operations already stuck in `UNKNOWN`.

## 12. Testing abnormal network conditions

The highest-value test eliminates the assumption "no response means not executed." Simulate a server receiving the request, performing the side effect, and then **failing to deliver the response back to the client**.

### Scenario matrix

| Scenario | How to simulate | What to verify |
| --- | --- | --- |
| DNS/connect failure before sending | Unreachable target or blocked TCP connect | Client classifies connection failure; creates no false business proof |
| Server receives request then sends no response | Test server accepts POST and holds socket silent | Client times out and moves to UNKNOWN; server recorded attempt |
| Server commits then drops connection | Test handler persists operation in test store then closes socket | Client is UNKNOWN, status lookup confirms success; no second operation created |
| Status received, body truncated | Server sends headers and half JSON then closes | Client rejects incomplete data; reconciles by operation ID |
| Gateway returns `504` while upstream commits late | Fake gateway times out, upstream finishes later | `504` is not treated as REJECTED; callback/lookup updates to SUCCEEDED |
| Server returns `202` | API returns operation ID, status PROCESSING | Client polls/tracks status without reporting completion prematurely |
| Two concurrent POSTs with same idempotency key | Send identical payload in parallel | Server performs business side effect once and handles second request per contract |
| Reused key with different payload | Resend with different amount | Server rejects or reports conflict; no new transaction created under old key |
| Status API briefly returns `404` | Simulate replication lag or retention window | Client does not infer "never processed" unless guaranteed by contract |
| Disconnect when client cancels | Cancel `Future`/`Mono` after server receives | Client does not assume rollback; reconciliation still runs |
| Retry after idempotency-key TTL expires | Simulate expired server TTL | Client warns or reconciles before risking duplicate execution |
| Expired token or `401` | Mock server rejects auth | Client refreshes token per policy; does not conflate auth failure with commit state of other attempts |

**Separate test levels:** unit tests verify outcome classification and state transitions; integration tests use a real HTTP server/mock proxy to simulate I/O; contract tests with providers verify statuses, keys, TTLs, and lookups. Backend deduplication tests must assert **the final count of persisted side effects**, not just HTTP success responses.

### JUnit + MockWebServer example: timeout even when server received POST

This example verifies two independent observations: **the server received the request**, while **the client received no response**. It does not yet simulate a DB commit; that belongs in integration tests with state storage.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.Test;

class AmbiguousOutcomeTest {
    @Test
    void serverReceivesPostEvenWhenClientTimesOut() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setSocketPolicy(SocketPolicy.NO_RESPONSE));

            HttpRequest request = HttpRequest.newBuilder()
                    .uri(server.url("/transfers").uri())
                    .header("Idempotency-Key", "op-42")
                    .timeout(Duration.ofSeconds(1))
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "{\"amount\":500000}"))
                    .build();

            HttpClient client = HttpClient.newHttpClient();

            assertThrows(HttpTimeoutException.class, () ->
                    client.send(request,
                            HttpResponse.BodyHandlers.ofString()));

            RecordedRequest received =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(received);
            assertEquals("POST", received.getMethod());
            assertEquals("/transfers", received.getPath());
            assertEquals("op-42",
                    received.getHeader("Idempotency-Key"));
        }
    }
}
```

This snippet uses `okhttp3.mockwebserver`-style MockWebServer APIs and JUnit Jupiter; other dependency versions may differ slightly in package names or server creation. The goal is demonstrating that a request can reach the server before the client times out, not demanding exact sub-second timeout precision across all CI environments.

### The most important test: commit succeeded but response lost

Build a fake stateful service with a "drop response" switch:

1. Client creates `operationId = op-42`, persists `CREATED`, and sends POST.
2. Fake service receives the operation, writes the side effect once to test storage, and intentionally drops the response.
3. Client receives an I/O/timeout error and stores `UNKNOWN`, **without** generating a new operation ID.
4. Client GETs status for `op-42`; fake service returns `SUCCEEDED` and the created resource.
5. Client transitions to `CONFIRMED_SUCCESS`; assert **exactly one** side-effect record was created.
6. Resend POST with **the same key and payload**; assert side-effect count does not increase.
7. Resend with **the same key and a different payload**; assert conflict returned and side-effect count stays unchanged.

This behavioral test delivers far more value than asserting that an internal helper returns an `UNKNOWN` enum. If the server runs multiple replicas, test concurrent deduplication and state durability across restarts. For real payment integrations, test only against sandboxes/synthetic test data and verify ledger counts—never real accounts.

## 13. Case study: order placement and billing service

An e-commerce system receives an order `order-915`. The gateway calls:

```http
POST /charges HTTP/1.1
Host: billing.example
Content-Type: application/json
Idempotency-Key: order-915-charge

{
  "orderId": "order-915",
  "amount": 129000,
  "currency": "VND"
}
```

Billing finishes processing and commits `charge-700`, yet the gateway receives `504 Gateway Timeout` from a proxy. At that moment, the buyer clicks "Retry payment."

**Decisions to make:**

1. Should the gateway report "Charge failed" based solely on HTTP `504`?
2. Should the gateway immediately generate a new key `order-915-charge-2` to call again?
3. If operation lookup returns `PROCESSING`, what should the status page display?
4. If billing receives the same key and payload again, what is the expected result?
5. If billing returns `SUCCEEDED` but the confirmation-email service times out, may the gateway charge again?

**Answers and explanations:**

1. **No.** `504` is a gateway response indicating upstream did not reply in time; it does not confirm upstream failed to commit. The charge state must be reconciled.
2. **No.** A new key can create a second charge. Reuse the existing operation ID/key, or look up the prior result per contract.
3. Display "Verifying payment" or an appropriate `PENDING` status while letting the buyer view the same order. Discourage submitting a new charge command while the outcome is unclear.
4. Billing should return the stored outcome, report in-progress, or perform idempotent replay per contract—never charging twice for the same operation.
5. **No.** Charging and sending email are separate business steps. Email can be retried via a background job/idempotent consumer without re-executing the charge.

Extension exercise: if the billing system has no status API, does not support idempotency keys, and shares no common reference key between parties, explain why the client **cannot guarantee** exactly-once charging after a timeout, and propose a new API contract or manual reconciliation process before dispatching new transactions.

## 14. Checklist before deploying an HTTP client

- [ ] Distinguish **no response received**, **HTTP error response received**, and **response received with non-terminal business state**.
- [ ] Never treat timeout, reset, cancellation, or HTTP `504` as proof the server rolled back.
- [ ] Clearly define `CONFIRMED_SUCCESS`, `REJECTED`, `PENDING`, and `UNKNOWN` per API contract.
- [ ] Generate and persist a **stable operation ID before sending**, reusing the same ID/key across retries of a logical call.
- [ ] Confirm the server enforces **real idempotency**, including key scope, TTL, and concurrent duplicate handling.
- [ ] Provide a way to **query or reconcile status** after transport errors; never interpret `404` without guarantees.
- [ ] Separate `202` responses from final outcomes; read status from bodies or linked resources.
- [ ] Design bounded retries with backoff/jitter, overall deadlines, and only when semantics are safe.
- [ ] For payments/orders, avoid issuing a new key while an old operation is `UNKNOWN`.
- [ ] Persist `UNKNOWN` state durably; run a scheduler or reconciliation process with operation-age alerts.
- [ ] Classify JDK, `RestClient`, and `WebClient` exceptions accurately into response vs transport failures.
- [ ] Test scenarios where the server **received/committed** while the client got no response, asserting zero duplicate side effects.
- [ ] Track attempt- and operation-level metrics; protect tokens, personal data, and operation lookups with authorization.
- [ ] Show clear user messaging when outcomes are unknown; never assert failure prematurely.

### References

- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status code semantics, idempotent methods, `202 Accepted`, and `504 Gateway Timeout`.
- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — HTTP error description structure; error representations do not resolve ambiguous outcomes on their own.
- [JDK `HttpClient`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — `send`, `sendAsync`, connect timeout.
- [JDK `HttpTimeoutException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpTimeoutException.html) — HTTP request timeout exception.
- [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient`, status handling, and HTTP request factories.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — handling HTTP responses, request exceptions, and reactive timeouts.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — propagating trace context across distributed systems.
