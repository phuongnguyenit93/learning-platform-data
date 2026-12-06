# Evaluating Retryability by Method, Status, and Transport Failure

## Lesson Objectives

After this lesson, you can:

1. Decide whether to **retry, wait and retry, check the outcome first, fix the request, or stop** by combining HTTP method, status code, network error type, and API contract.
2. Distinguish three independent questions: **can the failure recover on its own**, **is the operation safe to repeat**, and **can the request be replayed intact**.
3. Understand the difference between a **safe method**, an **idempotent method**, a business operation with deduplication, and a replayable request body.
4. Analyze scenarios where no response is received: errors before sending differ from errors after the request may have reached the server; **a timeout does not prove the operation failed**.
5. Evaluate status codes commonly considered for retries such as `408`, `429`, `502`, `503`, `504` and cases that should not be retried unchanged such as `400`, `401`, `404`, `409`, `412`, `415`.
6. Design a bounded retry policy with `Retry-After`, exponential backoff, jitter, timeouts/deadlines, and observability; apply it in a Java HTTP client.

This lesson belongs to the **Retries and Idempotency** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Alongside URLs, methods, status codes, headers, bodies, protocol versions, and connections, the module emphasizes reading transport failures and the request–response lifecycle semantically. The focus of this lesson is not "how many times to retry?" but **"is this request eligible to be resent?"**.

> **Decision principle:** A single status code or exception is not enough to allow a retry. You must combine **error recoverability + effect of repetition + evidence of whether the request was already applied + request replayability + retry budget**.

---

## 1. A Three-Dimensional Matrix Instead of a Status List

Suppose an HTTP client receives `503 Service Unavailable`. If the request is `GET /lessons/42`, retrying may be reasonable. But if the request is `POST /payments` and the transaction outcome is unknown, resending automatically could cause a **double charge**.

Similarly, for the same `POST /orders`, a failure **before the request leaves the client** is completely different from a failure **after the server committed while the response was lost on the network**.

Evaluate along three dimensions:

| Evaluation dimension | Question | Examples |
| --- | --- | --- |
| **Method and effect** | Does repeating the operation change the business outcome? | `GET` reads; `PUT` sets state; `POST` creates an order |
| **HTTP status** | What error did the server/gateway return, and is it likely temporary? | `429` requires slowing down; `503` may be maintenance |
| **Transport error and timing** | How far did sending/processing progress, and is the outcome certain? | Connect timeout differs from read timeout after commit |

Two more conditions always accompany these:

- **Replayability:** can the client still reproduce the exact method, URI, headers, and body of a valid send?
- **Retry budget:** are time, attempt count, traffic limits, and caller cancellation status still intact?

Only then can you decide. For instance:

```text
GET + 503 + deadline remaining          -> Can retry after backoff.
payment POST + read timeout             -> Verify transaction/use idempotency; do not retry blindly.
POST sending XML + 415                  -> Fix Content-Type and body; do not retry unchanged.
PUT setting state + 502                 -> May retry if request is identical; still check preconditions.
GET + invalid TLS certificate           -> Fix trust configuration; do not retry endlessly.
```

The examples above are guiding rules. **Endpoint contracts** may impose stricter conditions.

## 2. HTTP Methods Determine Safety When Repeating

### Safe and Idempotent Are Two Different Properties

A method is **safe** when its semantics do not request server state changes. A method is **idempotent** when executing multiple **identical** requests has the same **intended effect** as executing it once.

| Method | Safe per HTTP? | Idempotent per HTTP? | Initial retry assessment |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Usually safe to retry transient errors |
| `HEAD` | Yes | Yes | Usually safe to retry |
| `OPTIONS` | Yes | Yes | Can retry when needed |
| `TRACE` | Semantically yes | Yes | Almost unused; disabled by many systems |
| `PUT` | No | Yes | Can retry **same target state** if contract holds |
| `DELETE` | No | Yes | Can retry **same delete operation**; status may differ |
| `POST` | No | Not guaranteed | Requires proof of safety or deduplication mechanism |
| `PATCH` | No | Not guaranteed | Depends on patch contents and specific contract |

**Safe does not mean the server never writes logs or metrics.** Side effects not requested by the client can still occur. And **idempotent does not mean all responses are identical**.

### `PUT`: Same Target State, Potentially Different Status

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"displayName":"Minh"}
```

The first call may return `201 Created`, and a subsequent call `200 OK` or `204 No Content`. If both executions have the intended effect of `displayName = "Minh"`, idempotency holds even though the status/body differs.

However, if the client **changes the payload between attempts**, or the endpoint fails to implement proper `PUT` semantics, standard method idempotency cannot guarantee business safety across all implementations.

### `DELETE`: Subsequent Calls May Return `404`

```text
DELETE /documents/42 -> 204 No Content
DELETE /documents/42 -> 404 Not Found
```

The desired effect remains "the document no longer exists." The client needs to know whether the contract treats `404` on retry as an acceptable terminal state or requires different handling. **Do not automatically convert every `404` into `204`** unless the contract permits it.

### `POST` and `PATCH`: Not Idempotent by Default

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

Sending twice can create two orders. With a counter-increment patch:

```text
PATCH /counters/42
{"operation":"increment","by":1}
```

repeating can increment the counter twice. Some APIs may design `POST` or `PATCH` to be **business-level idempotent**, but that must be a **specific promise** of the endpoint, not a default property of the method.

### Evidence That the First Request Was Definitely Not Applied

A `POST` request that failed before sending any bytes can be reconstructed and resent without **duplicating the first attempt's effect**. However, conclude this only when there is **reliable evidence** that the request was not applied; an **exception name** from a library may not accurately establish that boundary.

HTTP allows a client to automatically retry a non-idempotent method when the client has **specific knowledge that the operation is actually idempotent**, or **knows with certainty that the initial send was not applied**. Proxies should not unilaterally retry a non-idempotent request without ensuring that safety.

## 3. Transport Errors: The Phase of Failure Changes the Decision

An HTTP client may observe only an exception rather than an HTTP status. When that happens, ask: **how far did the request bytes travel?**

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Origin
    Note over C,G: A. Connection not established
    C-xG: Connect failed / timeout
    Note over C: May retry connecting if error is temporary
    Note over C,G: B. Request in transit
    C->>G: POST /orders, possibly sent only partially
    G-xC: Connection reset
    Note over C: Unclear whether upstream executed the request
    Note over C,S: C. Server processed but response lost
    C->>G: POST /orders
    G->>S: Forward request
    S->>S: Write order #101
    S-->>G: 201 Created
    G-xC: Response lost
    Note over C: Read timeout does not prove order wasn't created
```

### A. Connection Error Before Sending the Request

Examples:

- Connect timeout because the host is temporarily unresponsive.
- `ECONNREFUSED` because the service just restarted or is not listening yet.
- Transient DNS resolution failure.
- Stale pooled connection that is no longer usable.

Retries can help in temporary cases. However:

- DNS **NXDOMAIN** from a nonexistent hostname is usually a configuration error, not transient.
- Invalid TLS certificates, hostname mismatches, or broken trust chains must be fixed—**never disable TLS verification to retry**.
- Wrong URLs, wrong ports, or static proxy misconfigurations will not turn right after multiple sends.

**Evidence required:** A "connect timeout" on a fresh attempt generally indicates that attempt did not send an HTTP message over the new connection, yet a library may retry silently under the hood or the application may have run an earlier attempt. Consider the **entire logical operation**, not just a single exception.

### B. Error Mid-Body Transmission

Consider a large file upload `POST`:

```http
POST /uploads HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream

[50 MB body in transit]
```

The connection resets after the client has sent 30 MB. You cannot assume:

- The server definitely processed nothing.
- The server received exactly 30 MB.
- The gateway did not buffer enough body to forward upstream.
- The server created no temporary records/files.

Retrying the entire upload is only appropriate when the endpoint contract handles it safely: for example, uploads with an **upload ID**, byte ranges, checksums, progress status, and detection of received parts. Otherwise, resending can waste bandwidth or duplicate data.

### C. Error While Waiting for the Response

This is the hardest scenario for write operations:

```text
Client sends POST /payments
Origin processes and commits payment successfully
201 or 200 response is lost due to read timeout
Client receives exception
```

The client **does not know whether the transaction completed**. Blind retries can duplicate payments. Use a **server-supported idempotency key**, query by business reference, or reconcile.

### D. A Status from a Gateway Does Not Prove Upstream Did Not Process

`502 Bad Gateway` and `504 Gateway Timeout` can occur because the gateway did not receive a valid or timely response from origin. A `504` after `POST` **is not proof** that origin did not create the order.

Conclusion: **transport errors without a status still carry vital semantics**, and **a 5xx status from a proxy** does not rule out that upstream already executed side effects.

## 4. Evaluating Status Codes by Self-Recovery Likelihood

An HTTP status conveys processing outcome at a specific layer. No status by itself tells you **whether a specific business effect can be safely repeated**.

| Status | Common meaning | Conditional retry evaluation |
| --- | --- | --- |
| `408 Request Timeout` | Server did not receive a complete request within allowed time | May retry, but still evaluate method/effect and replayability |
| `429 Too Many Requests` | Rate limit exceeded | Wait for `Retry-After` if present; throttle down, retry within budget |
| `500 Internal Server Error` | Unexpected server error | Retry only when there is basis that the error is transient and operation is safe |
| `502 Bad Gateway` | Gateway received invalid response from upstream | May be temporary; upstream may have already applied side effects |
| `503 Service Unavailable` | Service overloaded or temporarily under maintenance | Often retryable after backoff or `Retry-After` |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | May retry if safe; upstream state is **uncertain** |
| `421 Misdirected Request` | Current connection/server cannot handle request for that authority | May resend over **another suitable connection** per protocol semantics |
| `425 Too Early` | Server refuses to process request at risk of replay via early data | May retry **without early data** when client/protocol permits |
| `501 Not Implemented` | Server lacks functionality/method required to fulfill request | Do not retry unchanged unless deployment conditions changed |
| `505 HTTP Version Not Supported` | Server does not support that protocol version | Change negotiation/protocol capability; do not resend endlessly unchanged |

**`408`, `429`, `502`, `503`, `504`** are typically *candidates* for retry, not **blanket permission for every method**.

### `429` and `503` Require Respecting Backpressure

Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

The client should slow down, consider waiting, and avoid using instant retries as a way to "force through quota." If the deadline expires, **stop and report failure** rather than extending waits indefinitely.

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: text/plain; charset=utf-8

System is temporarily under maintenance.
```

`Retry-After: 5` suggests waiting **5 seconds**. This header may also contain an **HTTP-date**. Not every `429` or `503` sends `Retry-After`, and retrying remains the client's decision.

### `500` Is Not Always Transient

A `500` can occur **after the server has successfully written data but failed while building the response**. With `POST`, retrying a `500` without deduplication can create duplicate records. With a read `GET`, bounded retries may be acceptable if operational experience shows `500` is typically transient.

## 5. Status Codes Requiring Fixes or Reconciliation Instead of Raw Retries

| Status | What to do first | Why not retry unchanged? |
| --- | --- | --- |
| `400 Bad Request` | Fix request/body syntax | Persistent client error |
| `401 Unauthorized` | Check auth; may refresh token once per contract | Resending the same bad credential does not help |
| `403 Forbidden` | Check permissions and policy | Lack of authorization is not a network glitch |
| `404 Not Found` | Verify URI or resource state | Poll/retry only when API documents eventual consistency |
| `405 Method Not Allowed` | Use a method supported by the endpoint | Repeating the wrong method changes nothing |
| `409 Conflict` | Fetch fresh state and reconcile conflict | Must update condition/intent, not repeat blindly |
| `412 Precondition Failed` | Fetch fresh validator, inspect current changes | Stale `If-Match` will keep failing |
| `413 Content Too Large` | Shrink body or use chunked/part upload | Payload will not shrink on its own |
| `415 Unsupported Media Type` | Convert request format/coding | Response `Accept` does not fix invalid input |
| `422 Unprocessable Content` | Fix business data | Syntax is valid but instructions cannot be processed |

### `409` and `412` May Require a **New** Request

For example, a client performs a conditional document update:

```http
PUT /documents/42 HTTP/1.1
Host: api.example.test
If-Match: "version-7"
Content-Type: application/json

{"title":"Revised edition"}
```

If `If-Match` no longer matches, the server returns:

```http
HTTP/1.1 412 Precondition Failed
ETag: "version-8"
```

Repeating the **same `If-Match: "version-7"`** will not resolve the conflict. The client must read the updated document, decide whether to merge changes or abort, and then issue an appropriate request. **This is conflict resolution, not a raw request retry.**

If the first request **succeeded** but the response was lost, retrying `PUT` with the old `If-Match` may yield `412`. Never infer backwards that the first attempt failed: inspect the resource state/ETag to confirm whether the effect was achieved.

### `404` Has Contract-Based Exceptions

If an application creates an asynchronous job, after `202 Accepted` the client may `GET /jobs/99` until the result is ready. Under some eventual consistency contracts, a temporary `404` may be treated as a signal to keep polling. However, a **`404` from a mistyped URI** should not be retried endlessly.

### `401` After Token Refresh

A client can refresh credentials and resend the request **once conditionally**. That is **fixing authentication state**, not treating `401` as transient by default. Limit refresh cycles and evaluate business effects if the previous request could have executed.

## 6. Combining Method and Status: Initial Decision Matrix

This table assumes no configuration errors, a replayable body, and remaining time budget.

| Method/effect | `408`/`502`/`503`/`504` | `429` | `400`/`415`/`422` | `409`/`412` | Timeout with unknown server processing |
| --- | --- | --- | --- | --- | --- |
| `GET`/`HEAD` | Usually bounded retry | Wait per policy | Fix request | Re-read state/condition | Usually retryable |
| Contract-idempotent `PUT` | Can retry **same request** | Wait; check effect | Fix input | Reconcile validator | Can retry, check conditions |
| Contract-idempotent `DELETE` | Can retry | Wait if contract allows | Fix request | Reconcile state | Can retry; may see `404` next |
| `POST` creating new resource without dedup | **Do not retry blindly** | Do not retry blindly when effect unknown | Fix input | Reconcile | **Check outcome first** |
| `POST` with guaranteed app idempotency | Can retry same key/data | Wait and reuse key | Fix deliberately; do not change payload for same key | Per dedup contract | Can retry same key within TTL |
| `PATCH` relative increment | **Do not retry blindly** | Only if deduplicated | Fix input | Reconcile state | Risk of double increment |
| API-designed idempotent `PATCH` | Can retry if contract holds | Wait and bound | Fix request | Reconcile conditions | Depends on proven actual idempotency |

There is no "retry all 5xx" column. For non-idempotent requests, the scenario where upstream **committed and then lost the response** means even `502`/`504` require reconciliation.

### A Six-Question Rule

Before automatically resending, ask:

1. **Is the error recoverable?** Or is it a configuration/validation/permission error?
2. **Was an HTTP response received?** If so, does the status instruct waiting or fixing the request?
3. **Is the request safe to repeat?** Safe/idempotent by method and true endpoint semantics, or backed by deduplication?
4. **Is there proof the prior attempt was not applied?** If not, treat the outcome as uncertain for operations with side effects.
5. **Can the exact request be reconstructed?** Are body, stream, checksum, key, headers, and URI available to replay?
6. **Is retry budget left?** Deadline, attempt count, `Retry-After`, user cancellation, system load?

Retry only when these conditions are met and policy allows it.

## 7. Body Replayability Also Determines Retryability

An idempotent method can still be **hard to resend** if its body comes from a read-once source:

```text
PUT /large-file
Body streamed directly from a non-rewindable stream
First attempt transfers 70%, connection drops
Retry no longer has full source data
```

Checklist items:

| Component | What to guarantee on retry |
| --- | --- |
| Method and URI | Same logical operation; do not alter endpoint arbitrarily |
| Body | Can reproduce the **exact same data** and checksum if needed |
| Stream | Can open a new stream or re-read from the data source |
| Authentication | Valid token/cookie without altering operation meaning |
| Conditional headers | `If-Match`/`If-Unmodified-Since` are still interpreted correctly |
| Idempotency key | Keep the **same key** for the same operation; never generate a new key per attempt |
| Timestamp/signature | If re-signing is needed, follow server binding between signature and payload |
| Dynamic parameters | Avoid adding new nonces or transaction IDs that turn the request into a new operation |

### Java Example with Request Body

`HttpRequest.BodyPublishers.ofString(...)` builds from an in-memory string, making it easy to reproduce the same data on each attempt. But requests sourcing bodies from streams, random generators, or single-use sources must be designed to supply a fresh source. Even if a framework replays automatically, verify **business semantics**: a replayable stream does not make `POST` automatically idempotent.

### Do Not Confuse Retry with Resume

For large uploads, **offset-based resume** can be more efficient and safer than restarting from byte zero, but only if the server documents a multipart/chunked upload protocol, upload ID, byte ranges/checksums, and part acknowledgment. HTTP `Range` is primarily known for partial retrieval; **do not assume an upload endpoint supports write resumption** simply because HTTP has a range mechanism.

## 8. `Idempotency-Key`: Supporting Retries for Non-Idempotent Operations

Suppose an order creation API has a deduplication contract:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: op-7a9b42

{"sku":"BOOK-42","quantity":1}
```

The server can track a logical operation by **key**, account, endpoint, payload, and processing state. The client hits a read timeout after the server created the order, then resends:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: op-7a9b42

{"sku":"BOOK-42","quantity":1}
```

If the server genuinely supports deduplication per contract, it can return the recorded result or processing state **without creating a second order**.

### Non-Negotiable Contract Clauses

- **Key scope:** per account/tenant, operation, route, or API-wide?
- **Retention period:** when does the key expire? Retrying after TTL can create a new operation.
- **Payload binding:** how is the same key with a different body handled?
- **Concurrency:** how are two simultaneous requests with the same key synchronized?
- **In-flight state:** what response does a key currently being processed return?
- **External side effects:** storing a key in the API does not guarantee email sending or third-party payment occurs only once.
- **Retry response:** does it replay the original status/body or return the current resource? Must be clearly documented.

**Simply adding `Idempotency-Key` on the client is not enough.** The server must implement recording/reconciliation and guard the operation. This header name does not imply every HTTP endpoint supports it by default.

### If the API Lacks Deduplication

When a `POST` has an uncertain outcome:

1. Stop automatic retries.
2. Use a business reference ID to query whether the order/payment was created.
3. If a status-check endpoint exists, prefer using it.
4. If verification is impossible, report an **indeterminate** status and trigger reconciliation.
5. Send a new operation only when certain it will not duplicate effects.

For money transfers, reservations, order creation, and irrevocable notifications, verification matters more than trying to "get an HTTP 200 at all costs."

## 9. Evidence from HTTP/2, HTTP/3, and Stream Errors

HTTP versions change how requests/responses are **framed and transported**, not the idempotency semantics of `GET`, `PUT`, or `POST`.

In HTTP/1.1, a closed TCP connection after sending a request leaves the client uncertain of execution status.

In HTTP/2, independent **streams** on the same connection can be reset, or the connection can receive a `GOAWAY` frame. In certain cases, the protocol signals that **a stream was not processed by the server**:

- `GOAWAY` carries the last stream ID that the peer **might have processed**; stream IDs higher than that value can be considered for retry over a new connection per protocol semantics.
- `REFUSED_STREAM` indicates the stream was rejected prior to processing and differs from an arbitrary reset error.
- HTTP/3 likewise has specific stream errors, such as `H3_REQUEST_REJECTED`, used to indicate the request was not processed.

**Do not assume every `RST_STREAM`, connection read error, or HTTP/2/3 timeout guarantees "unprocessed."** HTTP libraries can surface high-level exceptions that strip frame details; rely on **trustworthy protocol signals exposed by the library**, rather than guessing from an exception message string.

Key point: **evidence that a request was not applied** can justify resending a method that is not idempotent by default, but you must use exact protocol-version error semantics and ensure no intermediary executed the business effect.

## 10. `Retry-After`, Backoff, and Retry Budgets

Even when a request is safe to repeat, retries can still overload a service further.

### `Retry-After`

Example:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 8
```

The value is **8 seconds**. The header can also hold an **HTTP-date**:

```http
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

For `429` and `503`, when the server provides a delay hint, the client should respect it if deadline remains. `Retry-After` also has a role in some redirects; that is redirect handling, **not retrying the same target**.

### Exponential Backoff and Jitter

An illustrative formula for **full jitter**:

```text
delayCap(k) = min(delayMax, delayBase * 2^k)
delay(k)    = random number in [0, delayCap(k)]
```

With `delayBase = 200 ms`, `delayMax = 3000 ms`:

| Retry # | Delay cap | Actual value |
| --- | --- | --- |
| 1 (k=0) | 200 ms | Random 0–200 ms |
| 2 (k=1) | 400 ms | Random 0–400 ms |
| 3 (k=2) | 800 ms | Random 0–800 ms |
| Subsequent | Increases, capped at 3000 ms | Random within cap |

If thousands of clients hit `503` simultaneously, jitter reduces the risk of all reconnecting at the exact same instant.

### Max Retries vs. Max Attempts

```text
maxRetries = 2  -> up to 3 sends (1 initial + 2 retries)
maxAttempts = 3 -> up to 3 sends (includes 1 initial)
```

### Overall Deadline vs. Per-Attempt Timeout

| Limit | Role |
| --- | --- |
| Connect timeout | Prevents waiting too long to establish a connection |
| Per-attempt timeout | Prevents a single request attempt from hanging |
| Overall deadline | Prevents total send + backoff sequence from exceeding time budget |
| Max attempts | Caps number of sends |
| Retry budget | Caps total retry volume to prevent load amplification |
| Cancellation | Stops sending once caller/user cancels |

A retry policy with `maxAttempts=3` and a 2-second per-attempt timeout **does not automatically guarantee** the entire operation finishes in 6 seconds: there is also backoff, connection setup, parsing, and processing time. Deadlines must be propagated and enforced end-to-end.

## 11. Multi-Dimensional Decision Flow

```mermaid
flowchart TD
    A[Observe error or status] --> B{Persistent error requiring request fix?}
    B -- Yes --> C[Stop retry, fix or handle error]
    B -- No --> D{Error likely transient?}
    D -- No --> E[Stop and report outcome]
    D -- Yes --> F{Can replay exact request?}
    F -- No --> G[Stop, restore data source or resume per contract]
    F -- Yes --> H{Safe to repeat request?}
    H -- Yes --> I[Check Retry-After and budget]
    H -- No --> J{Certain prior attempt was not applied?}
    J -- Yes --> I
    J -- No --> K{Guaranteed API idempotency?}
    K -- Yes --> I
    K -- No --> L[Check status or reconcile, do not retry blindly]
    I --> M{Deadline, budget remaining and not cancelled?}
    M -- No --> N[Stop]
    M -- Yes --> O[Wait backoff or Retry-After]
    O --> P[Send new attempt]
```

**This is an analytical workflow**, not the sole standard algorithm. For `421`, `425`, or stream errors, "retrying" also requires the right connection/early-data conditions; some `500`s require evidence of transience. Production systems also need auth, tracing, endpoint policies, and other bounds.

## 12. Java Example: Separating **Decision** from **Execution**

The Java snippet below illustrates a **policy classifier** based on method, status (if present), proof the prior attempt was not applied, deduplication capability, replayability, and retry budget. The code **does not send requests itself**, making decisions easy to unit-test before wiring up a real HTTP client.

```java
import java.util.Locale;

public class RetryDecisionExample {
    enum Action {
        RETRY_WITH_BACKOFF,
        WAIT_FOR_RETRY_AFTER,
        RECONCILE_FIRST,
        FIX_REQUEST,
        STOP
    }

    static boolean methodIdempotent(String method) {
        return switch (method.toUpperCase(Locale.ROOT)) {
            case "GET", "HEAD", "OPTIONS", "TRACE",
                 "PUT", "DELETE" -> true;
            default -> false;
        };
    }

    static Action decide(
            String method,
            Integer status,                // null if transport error
            boolean previousNotApplied,    // RELIABLE evidence
            boolean apiIdempotencySupported,
            boolean requestReplayable,
            boolean retryBudgetAvailable) {

        if (!requestReplayable || !retryBudgetAvailable) {
            return Action.STOP;
        }

        boolean safeToRepeat = methodIdempotent(method)
            || apiIdempotencySupported
            || previousNotApplied;

        if (status == null) {
            return safeToRepeat
                ? Action.RETRY_WITH_BACKOFF
                : Action.RECONCILE_FIRST;
        }

        if (status == 429 || status == 503) {
            return safeToRepeat
                ? Action.WAIT_FOR_RETRY_AFTER
                : Action.RECONCILE_FIRST;
        }

        if (status == 408 || status == 502 || status == 504) {
            return safeToRepeat
                ? Action.RETRY_WITH_BACKOFF
                : Action.RECONCILE_FIRST;
        }

        if (status == 400 || status == 405
                || status == 413 || status == 415 || status == 422) {
            return Action.FIX_REQUEST;
        }

        if (status == 409 || status == 412) {
            return Action.RECONCILE_FIRST;
        }

        // 500, 401, 403, 404, 421, 425 and other statuses
        // must be evaluated per contract or protocol signal.
        return Action.STOP;
    }

    public static void main(String[] args) {
        System.out.println(decide(
            "GET", 503, false, false, true, true
        )); // WAIT_FOR_RETRY_AFTER

        System.out.println(decide(
            "POST", null, false, false, true, true
        )); // RECONCILE_FIRST

        System.out.println(decide(
            "POST", null, false, true, true, true
        )); // RETRY_WITH_BACKOFF if real API has deduplication
    }
}
```

**Limitations of this illustrative code:**

- `apiIdempotencySupported` is only valid when there is **an API contract, properly preserved key/payload, and server implementation**; never set it `true` just because the client sends a header.
- `previousNotApplied` must rely on **trustworthy protocol/transport evidence**, not a guess from a generic error.
- `429`/`503` handling stops at "wait per policy"; it does not parse `Retry-After`, compute overall deadlines, apply jitter, or send requests.
- `500` is not automatically retried here; it can be added explicitly when you know a specific case is transient and safe.
- `421`/`425` require connection/early-data-aware retry handling and are not treated as generic overload statuses.
- If a server fails to implement method semantics properly, judging idempotency by method alone cannot guarantee business safety.
- The code uses **switch expressions**, requiring a supporting Java version (Java 14+); it can be rewritten with a traditional `switch` for older Java versions.

In production, equivalent logic should integrate with **per-endpoint policies**, HTTP clients, deadlines, retry budgets, status/error parsers, `Retry-After`, cancellation, and telemetry.

## 13. Practicing Outcome Classification with HTTP Examples

### Scenario A: GET Hits Overload

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
```

Assessment: `GET` is safe/idempotent, `503` is likely transient; if deadline remains and the server permits, **wait per `Retry-After` then retry**. If `Retry-After` is 5 seconds while the caller has only 2 seconds left, stop/surface the error to the caller instead of trying to wait.

### Scenario B: Order Creation POST Hits Gateway Timeout

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

```http
HTTP/1.1 504 Gateway Timeout
```

Assessment: `504` does not tell whether origin wrote the order. Without idempotency or a verification endpoint by business reference, **do not retry blindly**; query status or reconcile first.

### Scenario C: Conditional PUT Gets `412`

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
If-Match: "v3"
Content-Type: application/json

{"displayName":"Minh"}
```

```http
HTTP/1.1 412 Precondition Failed
```

Assessment: Even though `PUT` is idempotent, **do not retry unchanged** when a precondition has failed. Fetch the new resource version and decide whether to proceed.

### Scenario D: POST Sends Wrong Media Type

```http
POST /lessons HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{"title":"Unsupported Media Type","status":415}
```

Assessment: Change the media type and **actually convert the data to a format supported by the endpoint**. Do not retry the raw XML request.

### Scenario E: Response Lost After Server Succeeded

```text
POST /payments, transactionRef=TX-1001
Server processes and saves payment
Network drops before returning response to client
Client observes read timeout
```

Assessment: This is an **unknown outcome** on the client. Check `TX-1001` or retry using the **same idempotency key** if the server guarantees that behavior. If no mechanism exists, move to reconciliation; do not assume timeout = failure.

### Scenario F: Request Accepted for Asynchronous Work

```http
HTTP/1.1 202 Accepted
Location: /jobs/99
```

Assessment: `202` does not mean the request failed. If the contract confirms the job was accepted, **poll status at `/jobs/99`**; do not resend `POST` merely because the final output is not ready yet.

## 14. Controlled Testing Practice with `curl`

The commands below are **examples for a test server** at `http://localhost:8080`. They do not assert that the endpoint is running or actually implements retry/deduplication.

### GET with Bounded Retry

```bash
curl -i \
  --retry 2 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 5 \
  -H 'Accept: application/json' \
  http://localhost:8080/lessons/42
```

- `--retry 2` means **at most two retries** beyond the initial send, when curl encounters an error that version considers retryable.
- `--retry-delay 1` sets an illustrative wait interval without jitter.
- `--connect-timeout 2` limits the connection phase.
- `--max-time 5` bounds a single transfer per curl semantics; do not treat it as an overall deadline for all attempts.

Use `curl -v` and server logs to count the exact number of requests sent. How curl classifies retryable statuses and computes timing depends on version/configuration.

### Do Not Enable Retry-All-Errors for Transaction-Creating POST

```bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

If it times out and you do not know whether the server created the order, do not blindly re-run the same command. Do not enable overly broad retry flags on non-idempotent operations just to force a `200`.

### POST with **API-Supported** Idempotency

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: order-op-1001' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

If the test server implements deduplication for the endpoint, resend **the same key and same payload** and inspect the database: one logical operation must not create two orders. If the server does not support the header, it **provides no protection**.

### Testing Failures After Server Processing

To test the tricky scenario, build a **fault-injection endpoint in a test environment**:

1. Receive `POST` request and write data.
2. Commit successfully.
3. Intentionally close the connection before sending the response.
4. Let the client retry under the policy being tested.
5. Count records and side effects, not just client exceptions.

Only perform this in a **test environment**; never intentionally sever connections or repeat real transactions.

## 15. 20-Case Retry Decision Test Matrix

| Case | Method | Error/status | Accompanying conditions | Decision to verify |
| --- | --- | --- | --- | --- |
| T1 | `GET` | `503` | Deadline remaining | Bounded retry |
| T2 | `GET` | `429` | `Retry-After: 10` | Wait if budget permits |
| T3 | `GET` | `404` | Nonexistent URI | Do not retry unchanged |
| T4 | `GET` | Invalid TLS cert | Persistent error | Stop, fix configuration |
| T5 | `GET` | Read timeout | Replayable request | May retry |
| T6 | `HEAD` | `502` | Transient gateway error | Bounded retry |
| T7 | `PUT` | `504` | Truly idempotent PUT, replayable body | May retry |
| T8 | `PUT` | `412` | Stale `If-Match` | Reconcile, do not retry unchanged |
| T9 | `DELETE` | `204` then `404` on repeat | Delete-target contract | Check final state instead of asserting matching status |
| T10 | `POST /orders` | Read timeout | No deduplication | Query/reconcile first |
| T11 | `POST /orders` | Read timeout | Stable key/payload, server deduplicates | May retry per contract |
| T12 | `POST /orders` | `502` | Unknown if upstream processed | Do not retry blindly |
| T13 | `POST` | Connection error **verified before send** | Replayable body | May resend per policy |
| T14 | `PATCH` +1 increment | `503` | No deduplication | Do not retry automatically |
| T15 | Contract-idempotent `PATCH` | `503` | Deduplicated, replayable body | May retry per policy |
| T16 | `POST` | `415` | XML sent to JSON endpoint | Fix serializer/body |
| T17 | `GET` | `500` | No proof of transience | Do not enable unlimited retry; evaluate further |
| T18 | `GET` | `421` | Another connection with proper authority exists | Consider resending on another connection |
| T19 | `POST /jobs` | `202` | `Location` per contract | Poll job, do not create extra job |
| T20 | `GET` | `304` | Conditional revalidation request | Use cache validation, do not treat as retry error |

When testing, log **method/URI, body, request ID, idempotency key (if any), attempt count, status/exception, failure phase, wait duration, and actual server effects**. Looking at the final status alone is **not enough** to verify retry safety.

## 16. Multi-Layer Retries Can Amplify Incidents

Suppose:

```text
Client SDK: up to 3 sends
Gateway: up to 3 upstream calls per request
Internal service: up to 3 dependency calls per request
```

When every layer exhausts its budget, one logical operation can trigger up to:

```text
3 × 3 × 3 = 27 requests to the final dependency
```

This is **retry amplification**. The worse the outage, the more retry traffic can overwhelm the backend.

Mitigations:

- Assign **which layer owns retries** for each failure type.
- Propagate the **overall deadline** across services.
- Use a **retry budget** to cap retry volume relative to normal requests.
- Apply **jitter** to prevent synchronized client retries.
- Limit concurrency/rate; respect server backpressure.
- Use a **circuit breaker** when a dependency fails persistently.
- Keep the same **idempotency key** across related attempts if the API supports it.
- Do not retry requests cancelled by the caller or whose business intent has lapsed.
- Measure retry rate, added latency, and actual recovery success.

Do not try to solve every `5xx` by raising `maxAttempts`. Configuration issues, business bugs, or sustained bottlenecks need root-cause fixes.

## 17. Observing Final Effects, Not Just HTTP Outcomes

Evaluating retryability requires **tracing and reconciliation** when responses are lost.

| Observable data | Purpose |
| --- | --- |
| Correlation/trace ID | Correlate attempts across intermediaries |
| Attempt index | Know which send attempt failed |
| HTTP status or exception type | Classify response/transport error |
| Proven phase | Know whether failure occurred before sending, mid-send, or post-processing |
| Idempotency key | Identify logical operation for deduplication |
| Method/endpoint name | Assess idempotency risk |
| Business execution count | Detect double writes even when client saw one response |
| Retry delay and `Retry-After` | Inspect backpressure handling |
| Exhausted deadline/budget | Understand why retries stopped |
| Reconciliation outcome | Confirm final effect when response was uncertain |

**A trace ID does not replace an idempotency key.** Trace IDs track execution paths; idempotency keys identify operations to deduplicate per contract. One logical operation can span multiple attempts/trace spans while retaining the same key.

Also avoid logging full tokens, cookies, payment details, or sensitive request bodies. Tracing must comply with security and privacy policies.

## 18. Misconceptions to Avoid

| Misconception | Correct understanding |
| --- | --- |
| "Any method can retry `503`." | Temporary status does not guarantee business effect safety |
| "`GET` never has side effects." | GET is safe by semantics; servers still log/meter; poorly designed APIs can cause side effects |
| "`PUT` retries must return the same response as the first call." | Idempotency means intended effect, not identical status/body |
| "`POST` with the same JSON is naturally idempotent." | Sending two POSTs can create two resources |
| "Read timeout means the server did not commit." | Commit may succeed before the response is lost |
| "`504` proves upstream did nothing." | Gateway does not know; upstream may have committed |
| "All `500`s are transient." | Errors can persist or occur after side effects |
| "`401` should be retried unchanged repeatedly." | Handle authentication; may refresh once per contract |
| "`412` just needs retrying the old PUT until it succeeds." | Precondition mismatch requires conflict resolution |
| "Every body stream is replayable." | Some streams are read-once; must be able to reopen source |
| "Having `Idempotency-Key` guarantees exactly once everywhere." | Depends on server, TTL, concurrency, and secondary systems |
| "`Retry-After` is always seconds." | Can be delay-seconds or HTTP-date |
| "Backoff is enough; no need for max attempts." | Need deadlines, max attempts, and budgets |
| "`202` and `304` are errors to retry." | `202` usually leads to polling; `304` is cache validation |
| "Every stream reset proves unprocessed." | Requires reliable, specific protocol signals |
| "Retrying at every layer makes the system stronger." | Can amplify traffic and worsen incidents |

## 19. Self-Check Questions and Scenarios

**Q1.** Why is a payment `POST /payments` receiving `504` more dangerous than `GET /lessons/42` receiving the same `504`?

**Q2.** An idempotent `PUT` has `If-Match: "v3"`, yet a retry gets `412`. Can you conclude the first attempt failed? What should you do?

**Q3.** A client receives a connection reset after sending the entire `POST` body. Can you assert the server has not processed it?

**Q4.** Given `429 Too Many Requests` and `Retry-After: 20`, the caller has 4 seconds of deadline left. How should the policy decide?

**Q5.** A client retries an upload using the same URI, but the body is read from a non-rewindable stream. What is the problem?

**Q6.** `GET` returns `415`. Will retrying the exact same request fix the error? What should you inspect?

**Q7.** A `POST` sends `Idempotency-Key`, but the server does not advertise support. Can it be automatically retried after a read timeout?

**Q8.** With a `PATCH` that increments a count by `1`, what happens if the first attempt succeeded but the response was lost?

**Q9.** What kind of evidence can HTTP/2 `GOAWAY` provide that is more useful than a generic connection reset?

**Q10.** Explain why `maxRetries = 2` does not mean `maxAttempts = 2`.

**Q11.** When `GET` receives `500`, what factors help decide whether retrying is useful better than "always retry 500"?

**Q12.** `POST /jobs` returns `202 Accepted` and `Location: /jobs/99`. What should the client do?

**Q13.** Why should you avoid enabling retries across SDK, gateway, and service simultaneously without a shared budget?

**Q14.** List at least six facts to record when investigating a payment suspected of executing twice after a timeout.

### Suggested Answers

1. `GET` is safe/idempotent; a payment `POST` may have executed and repeating would duplicate the effect.
2. No. The first attempt may have succeeded and the response was lost. Read the current state and validator to reconcile.
3. No. Gateway/upstream may have received and processed it; the outcome is uncertain.
4. Do not wait 20 seconds past the deadline to retry; stop and return an error or hand off per contract.
5. The request is not replayable; a retry may send incomplete/different data. A re-readable source or resume protocol is needed.
6. Retrying unchanged usually fails; check the request body's `Content-Type`/`Content-Encoding` and the endpoint contract.
7. No. The header only works if the server implements deduplication with a clear contract.
8. The counter may increment twice. Idempotency or reconciliation is required.
9. It can identify certain streams not yet processed by the peer, allowing retry over a new connection per protocol semantics.
10. `maxRetries = 2` usually means one initial attempt plus up to two retries; `maxAttempts = 2` includes the initial attempt.
11. Check whether the error is transient, whether the method is safe, whether effects occurred, deadline, and operational evidence.
12. Poll/query `/jobs/99` per contract; do not resend POST just because the job is not finished.
13. Retries multiply across layers and cause overload; a unified retry budget and coordination are needed.
14. Method/URI, business reference ID, idempotency key, attempt IDs, timeout type, commit timestamp, record counts, gateway/upstream logs, third-party payment status.

## Remember

- **Evaluating retryability is multi-dimensional**: method/effect, status, transport error phase, evidence of prior processing, replayability, and budget.
- **`GET`/`HEAD` are usually easier to retry than `POST`/`PATCH`**; `PUT`/`DELETE` are semantically idempotent yet still require contract compliance and concurrency handling.
- **`408`, `429`, `502`, `503`, `504` are retry candidates, not permission to retry every request**. `400`/`415` require fixing input; `409`/`412` require state reconciliation.
- **Read timeouts and gateway timeouts do not prove the server did not commit**. For operations with side effects, prioritize verification, reconciliation, or server-guaranteed idempotency.
- **Retry only when the request is replayable**, deadline/attempt budget remains, and `Retry-After` plus backoff+jitter are applied as appropriate.
- **A good retry policy stops at the right time** and does not amplify load across layers.
- When analyzing HTTP communication, connect **URI/method → request headers/body → error timing/status → idempotency → retry policy → response/final business effect**.

The final question before every retry is not just "*might the server be healthier this time?*", but also **"if the previous attempt actually succeeded, what will resending this do?"**. That is how to evaluate retryability properly without turning a connection error into a business error.
