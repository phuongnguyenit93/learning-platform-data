# Distinguishing Transport Errors, Protocol Errors, and Business Errors

## 1. A failed request does not mean there is only one kind of error

A sales application sends a request to reserve three items in the warehouse. After a few seconds, the screen shows "Unable to reserve stock." There are at least three completely different causes:

- The network dropped before the application received a response. The application **cannot be sure** whether the server processed the request or not.
- The application sent content in a format not accepted by the API, such as declaring an unsupported `Content-Type`. The server received the request but rejected it at the communication layer.
- The request was transmitted and understood properly, but the warehouse only had two items left. The server **rejected it under business rules** due to insufficient stock.

If all three are lumped into a single message or a single retry mechanism, the application may duplicate orders, hide programming bugs, or add load to the system. In API integration, you must distinguish:

1. **Transport error:** the message could not traverse the network or could not be received completely and reliably.
2. **Protocol error:** sender and receiver are not exchanging messages according to the agreed technical rules or communication format.
3. **Business error:** the message was understood and processed far enough to determine that the request does not satisfy business conditions.

These three categories are a **root-cause analysis framework**, not a rigid rule assigning every HTTP status to one group. A service may return a valid HTTP code to report errors from a dependent system, security policy, or internal failure; those cases must be named accurately according to their cause.

| Criterion | Transport error | Protocol / format error | Business error |
| --- | --- | --- | --- |
| Which part had an issue? | Connectivity, transmission, timeout, TLS, or network path | HTTP message, method, media type, request syntax/representation per contract | Business rules, resource state, execution preconditions |
| Does the client get an HTTP response? | Usually **no**, or the response is interrupted/incomplete | Usually **yes**, an HTTP response indicating rejection or decoding failure | Usually **yes**, an HTTP response and business error code |
| Can you infer the server did not process? | **No**, especially once the request was sent and the client lost the response | Depends on where it was detected and API guarantees | Per published business rules; e.g., insufficient stock means no reservation created |
| What should the client do first? | Check network/timeout errors; verify retry safety | Fix the request, version, or protocol interpretation | Adjust business decision or guide the user |

## 2. Placing errors into the right stage of the request–response lifecycle

An API call over HTTPS has multiple steps: domain name resolution, connection, TLS handshake, sending the HTTP request, passing through a gateway or proxy, authentication and data validation, executing business logic, writing state, sending the HTTP response, and reading/decoding the response on the client.

```mermaid
flowchart LR
    C["Client builds request"] --> T["DNS / connect / TLS"]
    T --> H["HTTP server / gateway"]
    H --> V["Validate headers, body, permissions"]
    V --> B["Execute business rules"]
    B --> R["Package HTTP response"]
    R --> X["Client receives and decodes"]
    T -. "Disconnect, handshake error" .-> ET["Transport error"]
    H -. "Invalid message or media type" .-> EP["Protocol error"]
    V -. "Malformed JSON" .-> EP
    B -. "Insufficient stock, invalid state" .-> EB["Business error"]
    R -. "Body did not arrive intact" .-> ET
```

The diagram is a conceptual model, not a rigid sequence for every implementation. A gateway may authenticate before reading the body; a proxy may return errors itself; JSON decoding may happen inside a framework or the application. **A single error observed at the client can originate from multiple components.** Inspect actual evidence before concluding.

### 2.1. Five boundary points to observe

| Stage | What the client observes | What can and cannot be inferred |
| --- | --- | --- |
| Unable to connect: DNS, TCP, TLS | Connection exception, no reliable HTTP status | No successful exchange with the endpoint on that connection attempt; do not infer business state from this error |
| Request sent, then connection lost | Socket reset, response wait timeout, connection closed | **Uncertain** whether the server executed side effects or not |
| Status and headers received | E.g., `415`, `409`, or `503` | The transport delivered at least the start of an HTTP response; inspect status semantics and source |
| Interrupted while reading body | Missing response bytes, decoding error from truncated body | Server-side behavior may already have occurred; current response is insufficient to rely on |
| Complete valid response read | HTTP status, headers, error or success body | Can classify per contract; still do not infer guarantees outside the contract |

**Distinguish observed error from root cause:** the client seeing a timeout is an observation; the root cause may be the network, a proxy, an overloaded server, or slow business work. Logs from client, gateway, and service pinpoint where it arose; classification should reflect the detecting layer and verified cause.

## 3. Transport errors: no sufficiently reliable HTTP outcome

Transport errors occur when a party cannot establish or maintain network communication to receive a complete message. Typical cases:

| Situation | Client symptom | What to watch out for |
| --- | --- | --- |
| Domain name cannot be resolved | DNS lookup failure | Wrong domain/config or DNS issue; continuous unbounded retries rarely help |
| Cannot establish TCP connection | Connection refused, connect timeout | Server not listening on port, network block, bad routing, or overload |
| TLS handshake does not complete | Invalid certificate, hostname verification error, handshake error | May be misconfiguration or security risk; **never bypass certificate checks** just to make a request pass |
| Connection reset after sending request | Connection reset, broken pipe | Uncertain how far the server processed the request |
| Waiting for response exceeds client limit | Read timeout, deadline exceeded | Server may still be executing or already finished |
| Response truncated while reading | Incomplete response body, connection closed | Status may have arrived, but no complete response to analyze |

Here `connect timeout` and `read timeout` have different diagnostic value. A connect error happens before sending the request over that connection; a response-wait error can appear **after the server already wrote data**. However, intermediate infrastructure may perform multiple attempts or reuse connections, so do not use a single error string to guarantee no side effects occurred anywhere in the system chain.

### 3.1. Timeouts are the caller's wait limit, not a business outcome

For example, an application sends:

```http
POST /v1/inventory-reservations HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <access-token>
Idempotency-Key: reserve-ORD-5831-01
Content-Type: application/json

{
  "orderId": "ORD-5831",
  "sku": "SKU-1024",
  "quantity": 3
}
```

Suppose the client waits at most 2 seconds and hits a timeout. The server may **not have received the request**, may have received it without processing yet, may have created the reservation and lost the reply, or may still be processing. Therefore:

> **A timeout does not mean the transaction failed, nor does it confirm the transaction succeeded.**

If the client immediately resends `POST` with **a new intent**, the system may create two reservations. The consumer needs a safety mechanism such as an idempotency key or result lookup via `orderId`/task ID supported by the contract. Retry design is covered in section 7.

### 3.2. Watch out for errors created by the browser or client itself

A call from a browser can fail due to **CORS policy** even though the server returned an HTTP response to the network request. The browser blocks JavaScript from reading an unauthorized response, and the error is sometimes surfaced similarly to a network error. CORS is a browser access policy at the origin boundary; do not conclude the backend service is dead solely from a "Failed to fetch" message.

Similarly, a client proactively canceling a request via `AbortController` or closing the application generates an abort/cancellation error; the cause is that the caller stopped waiting. The server has not necessarily canceled the corresponding task. Record **client cancellation** and **deadline** clearly in incident observability.

## 4. Protocol errors: both sides do not interpret the message by the same rules

HTTP defines methods, URIs, headers, message framing, and status codes. The API contract adds content formats (such as JSON), representation versions, request/response rules, and data types. Errors at this boundary fall into two situations:

1. **Violating or failing to parse HTTP rules:** malformed HTTP request, invalid header, unsupported method, unacceptable media type.
2. **Violating the published representation structure:** malformed JSON syntax, missing required field, invalid data type, or response not matching the committed schema.

Some documentation calls the second group **input/contract validation errors**, rather than "HTTP protocol errors" in the narrow sense. In design and monitoring, separate these two subcategories to pinpoint root causes; in this lesson, both sit at the **message-interpretation boundary**, before evaluating business conditions.

### 4.1. Example request rejected due to protocol/format

Suppose the API accepts only JSON, but the caller sends:

```http
POST /v1/inventory-reservations HTTP/1.1
Host: inventory.example.test
Content-Type: text/plain

orderId=ORD-5831&sku=SKU-1024&quantity=3
```

An appropriate response might be:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/json

{
  "error": {
    "code": "UNSUPPORTED_MEDIA_TYPE",
    "message": "Endpoint accepts application/json only"
  }
}
```

If `Content-Type` is `application/json` but the body is `{"quantity":`, the server usually returns `400 Bad Request` for invalid JSON syntax. If the JSON is valid but `quantity` is sent as a string instead of an integer, it may return `400` or `422 Unprocessable Content` depending on the API convention. The exact code must be published in the contract; there is no universal rule that "invalid schema is always 422."

| Situation | Common HTTP status | Nature |
| --- | --- | --- |
| HTTP message structurally unprocessable | `400 Bad Request` | Request has invalid syntax or framing |
| Method not supported for the resource | `405 Method Not Allowed` | Inappropriate method; HTTP requires the server to include an `Allow` header in a 405 response |
| Request `Content-Type` not accepted by endpoint | `415 Unsupported Media Type` | Sent content format is inappropriate |
| Cannot produce a representation matching `Accept` | `406 Not Acceptable` | Cannot find a response format matching content negotiation; behavior can vary by server |
| Body exceeds configured limit | `413 Content Too Large` | Request content size limit |
| Headers too large | `431 Request Header Fields Too Large` | Request header field limit |
| Malformed JSON or missing required field | Usually `400` | Representation/input contract mismatch; another appropriate convention may be used |

Key point: when the server returns `415` with a valid JSON error, **HTTP worked**. The error lies in how the client used the protocol or contract, not in the network failing to deliver the request.

### 4.2. A response violating the contract is also an error

Not only the caller can produce formatting errors. The provider might return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"reservationId": "RSV-9027", "reservedQuantity": "3"}
```

If the contract specifies `reservedQuantity` must be an integer, `"3"` is a **provider-side representation compatibility error**. The client should not silently coerce every string value into a number if the contract forbids it; doing so can mask an incorrect server implementation. Depending on criticality, the client can log a decoding/validation error, use a safe fallback, and notify the provider team.

Another example is a `204 No Content` response where the client still tries to parse mandatory JSON. If the contract genuinely allows `204`, **the client must handle an empty body**; conversely, if the API always promises a body on success and unexpectedly returns `204`, that is a behavioral/response change to investigate.

### 4.3. Do not equate "HTTP status 4xx" with "protocol error"

- `401 Unauthorized` is an HTTP signal of **missing valid authentication**; the cause may be an expired credential or misconfiguration. It does not prove the HTTP message syntax is wrong.
- `403 Forbidden` indicates **the operation is not permitted** even though the server understood the request; this is an access/authorization policy error.
- `404 Not Found` can reflect a nonexistent resource or a policy against disclosing the resource; it does not necessarily mean a malformed URL.
- `409 Conflict` can reflect a business state conflict or a deduplication key conflict.
- `429 Too Many Requests` reflects a rate-limiting policy; it is an operational/contract rejection, not evidence of a malformed message.

**Status codes are communication signals; root-cause classification must rely on contract semantics and failure location.**

## 5. Business errors: valid request, but preconditions to execute are not met

A business error occurs when the server understands the request and can evaluate domain rules, yet cannot or is not allowed to produce the outcome the caller wants.

For a reservation API:

- The SKU and warehouse exist, but available quantity is less than requested.
- The order was already canceled, so no further stock can be reserved.
- The reservation has expired and can no longer be confirmed.
- A user requests a refund past the allowed window.
- A promotion does not apply to that customer segment or time period.

Example: the client requests 3 items, while the warehouse has only 2 left. The server returns:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json
X-Request-Id: req-a731

{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Insufficient available stock to reserve 3 items",
    "requestId": "req-a731",
    "details": {
      "requestedQuantity": 3,
      "availableQuantity": 2
    }
  }
}
```

In this **illustrative contract**, `409 INSUFFICIENT_STOCK` means **no new reservation was created**. That is an observable guarantee the caller relies upon. If inventory figures must be protected, the API may omit `availableQuantity` for some callers; who gets to see error details is also part of the contract.

Business errors are not necessarily technical incidents: the system may be functioning properly when rejecting an under-stocked reservation. The client should offer alternatives, such as reducing quantity, switching warehouses, or showing out-of-stock, and **not repeatedly retry the exact same request**.

### 5.1. Distinguishing syntax validation from business validation

| Request | Evaluation | Example response |
| --- | --- | --- |
| `quantity: "three"` instead of integer | Wrong data type/representation | `400 INVALID_REQUEST` |
| `quantity: 0` when contract requires positive number | Invalid input domain value | `400` or `422` per published convention |
| `quantity: 3`, warehouse has only 2 | Well-formatted input, **business conflict** | `409 INSUFFICIENT_STOCK` |
| `quantity: 3`, order already canceled | Business state conflict | `409 ORDER_CANCELLED` |
| `quantity: 3`, sufficient stock and permissions | Business conditions satisfied | `201 Created` with reservation ID |

Do not rely solely on the HTTP number to classify the error type. Stable business codes like `INSUFFICIENT_STOCK` or `ORDER_CANCELLED` let applications decide behavior reliably; human-readable `message` strings may change language and phrasing.

## 6. Valid HTTP errors that do not fit simply into the three groups

For accurate analysis, recognize cases of **server-side or infrastructure technical failures** reported via a valid HTTP response:

| HTTP status | Common signal | What not to conclude |
| --- | --- | --- |
| `500 Internal Server Error` | Server encountered an unexpected failure while processing | "Client sent bad protocol" or "business logic validly rejected it" |
| `502 Bad Gateway` | Gateway/proxy received an invalid response from upstream | "Client cannot connect to network"; client may have received a full HTTP response from the gateway |
| `503 Service Unavailable` | Service temporarily unavailable/overloaded/under maintenance | "Request definitely had no side effects" |
| `504 Gateway Timeout` | Gateway/proxy did not receive a timely response from upstream | "Business server definitely did not execute the request" |
| `429 Too Many Requests` | Quota/rate limit policy rejected the call | "Must resend immediately" |

These codes usually belong to **operational, availability, or service-dependency errors**. They are **expressed using valid HTTP protocol messages**. When categorizing in monitoring systems, you can add a `server/infrastructure` bucket rather than forcing every `5xx` into "protocol error."

In particular, `504` is a timeout **from the gateway's perspective**; upstream may still be processing or may have committed state without getting its response through the gateway in time. For writes, a result-verification mechanism is needed before retrying. The `Retry-After` header, if provided and applicable, indicates how long the server suggests waiting, but does not make a non-idempotent operation safe to retry.

## 7. Deciding how to handle errors: retry or fix the request?

Retrying is useful only when the cause may be transient **and** resending will not cause unwanted side effects. Evaluate these two conditions **independently**:

1. **Recoverability:** might the failure clear after a short wait? For example, `503` due to overload differs from `415` due to a wrong `Content-Type`.
2. **Repeat safety:** if the previous request actually succeeded, would resending create an incorrect outcome?

| Observed situation | Priority action | Retry? |
| --- | --- | --- |
| Persistent DNS or wrong hostname | Check configuration; alert operations | Do not retry aggressively |
| TLS certificate/hostname validation failure | Fix certificate, config, or trust store; do not skip TLS verification | Do not retry endlessly or bypass TLS |
| Connection loss/read timeout on read-only `GET` | May retry within limits, timeouts, and backoff | Usually yes, since `GET` is contractually safe/idempotent |
| Timeout after `POST` creating a reservation | Use the same idempotency key within its window; or look up result first | Only if contract supports safe retries |
| `400`, `405`, `406`, `415` due to malformed request | Fix method, headers, body, or negotiation | Do not loop the exact same request |
| `401` or `403` | Check auth flow/permissions, acquire valid credentials if needed | Do not treat as a transient network error |
| `409 INSUFFICIENT_STOCK` | Reduce quantity, switch warehouse, or propose alternatives | Do not immediately retry identically |
| `429` or `503` with `Retry-After` | Wait as indicated and perform bounded retries if operation is safe | Conditional |
| `502`/`504` on write requests | Reconcile status or idempotency first | Conditional; avoid duplicate side effects |
| Provider returns body violating schema | Log contract violation, execute safe fallback | Retrying is not a default fix |

### 7.1. Synchronous retries and idempotency keys

Suppose the API publishes the following rule for `POST /v1/inventory-reservations`:

- The client sends a unique `Idempotency-Key` for **one reservation intent**.
- Within 24 hours of first processing, the same caller identity, endpoint, key, and payload will **not create a second reservation**; the server returns the stored result as defined in the contract.
- Reusing the same key with a different payload is rejected with a published error code, e.g., `409 IDEMPOTENCY_KEY_CONFLICT`.
- After the key expires, the client must reconcile status via a lookup mechanism rather than assuming resending is safe.

This is an **illustrative design**, not a default rule of HTTP or of every API using the `Idempotency-Key` header.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant S as Inventory Service
    C->>G: POST reserve stock, key=K
    G->>S: Forward request
    S->>S: Create reservation RSV-9027
    S-->>G: 201 Created
    G--xC: Response lost on network
    Note over C: Timeout, side effects unknown
    C->>G: Identical POST, key=K
    G->>S: Forward request
    S-->>G: Stored result, no second creation
    G-->>C: Result corresponding to key=K
```

The diagram emphasizes that **the client cannot tell the outcome from the first timeout alone**. Deduplication must be **properly and completely implemented by the server**; merely adding a header on the caller side does not create safety guarantees.

### 7.2. Backoff, limits, and deadlines

For retryable errors, use:

- **Finite retry attempts**; avoid infinite loops.
- **Backoff** (increasing wait intervals), optionally with randomness (*jitter*) so multiple clients do not retry simultaneously.
- **Overall deadline** for the whole process, in addition to per-attempt timeouts.
- **Retry budget** or caps on extra requests to protect an overloaded system.
- **Respect `Retry-After`** when published and indicated by the server.

For example, a 2-second request with three attempts can exceed the total wait time a screen allows. The retry plan must fit UX targets, service latency, and business risk tolerance. Do not raise wait limits indefinitely just to reduce visible errors.

## 8. Client-side error classification pattern

An application needs to separate **network call failures**, **HTTP error responses**, **decoding/schema violations**, and **structured business errors**.

The pseudocode below illustrates the sequence, independent of framework:

```text
function callApi(request):
    try:
        response = sendAndReceiveHttp(request)
    catch NetworkOrTimeoutError:
        return TRANSPORT_UNKNOWN_OUTCOME

    if response.bodyIsTruncated:
        return INCOMPLETE_RESPONSE_UNKNOWN_OUTCOME

    if not response.matchesExpectedRepresentationRules:
        return PROTOCOL_OR_CONTRACT_ERROR

    if response.status indicates successful result:
        return SUCCESS(response.data)

    if response.status indicates known business refusal
       and response.error.code is documented:
        return BUSINESS_ERROR(response.error.code, response.error.details)

    if response.status indicates authentication or authorization failure:
        return ACCESS_ERROR(response.status)

    if response.status indicates temporary server/gateway failure:
        return SERVER_OR_DEPENDENCY_ERROR(response.status)

    return UNKNOWN_HTTP_ERROR(response.status)
```

In real implementations, also handle `204 No Content` (no body), `202 Accepted` (request accepted but possibly incomplete), content types, size limits, encoding, and status-specific schemas. A `202` status must not be automatically displayed as "business operation completed" if the contract describes asynchronous processing.

### 8.1. Concrete example with JavaScript `fetch`

A common pitfall: in browser `fetch`, HTTP responses like `404` or `503` **usually still resolve the Promise** to a `Response` object. `fetch` rejects in cases such as network errors, aborted requests, or certain request setup failures. Therefore, check `response.ok` and `response.status` explicitly rather than treating every exception as a business error.

```javascript
async function getOrder(orderId, signal) {
  let response;
  try {
    response = await fetch(
      "/v1/orders/" + encodeURIComponent(orderId),
      { headers: { Accept: "application/json" }, signal }
    );
  } catch (err) {
    // Network, abort, or request setup failure; no usable HTTP response yet.
    return { kind: "transport-or-client", cause: err };
  }

  let data;
  try {
    // Example assumes this endpoint always returns JSON when a body is present.
    data = response.status === 204 ? null : await response.json();
  } catch (err) {
    // HTTP response received, but body failed to read/decode properly.
    return { kind: "invalid-response", status: response.status, cause: err };
  }

  if (response.ok) {
    return { kind: "success", status: response.status, data };
  }
  if (response.status === 404 && data?.error?.code === "ORDER_NOT_FOUND") {
    return { kind: "business", code: "ORDER_NOT_FOUND" };
  }
  return { kind: "http-error", status: response.status, data };
}
```

This example demonstrates **separating error channels**, not a production-complete HTTP client: it does not validate response schemas, check `Content-Type`, cap body size, or implement retries. If `response.json()` fails, the cause may be malformed JSON, an unexpectedly empty body, or an interrupted read stream; detailed logging and classification must inspect the actual failure.

## 9. Recording errors at the right layer for investigation and operations

A sound system records errors from the perspectives of **client, gateway, and service**:

| Component | What to log | What it clarifies |
| --- | --- | --- |
| Client | Operation name, request ID if received, start/end timestamps, exception type, timeout, status, contract error code | Did the caller receive an HTTP response? |
| Gateway/proxy | Method, route, chosen upstream, status returned to client, upstream wait time, gateway retry count if any | Did the error occur before or after the gateway forwarded the request? |
| Service | Correlation/request ID, input validation outcome, business outcome, handled internal error code, actual state change | Did the request execute? Were there side effects? |

In multi-tier services, standardizing a correlation ID like `X-Request-Id` or system-compatible trace context links logs together. However, **a request ID is not the sole proof of a transaction**: cross-check order IDs, reservation IDs, and authoritative data sources, subject to access permissions.

Do not log raw access tokens, passwords, card details, or full sensitive payloads just for investigation. For business error codes, descriptions can provide helpful context without exposing internal implementation details to unauthorized clients.

### 9.1. Measuring the right metrics

For a stock reservation endpoint:

- **Client transport failure rate:** fraction of calls without a complete HTTP response, separating timeouts, aborts, and connection errors.
- **Protocol/schema error rate:** fraction of requests rejected for syntax, media type, or schema; group by consumer version to spot buggy client deployments.
- **Business refusal rate:** fraction of rejections by cause such as out-of-stock or canceled orders; do not automatically interpret rising business errors as technical instability.
- **Server/gateway failure rate:** fraction of `5xx` or dependency errors, alongside latency, load, timeouts, and upstream health indicators.
- **Latency and completion rate:** measure duration and business outcomes, especially with async processing.

A high `409 INSUFFICIENT_STOCK` rate during a promotion may reflect demand exceeding inventory, not necessarily a server outage. Conversely, a sudden spike in `503` signals a need to inspect service capacity. SLI/SLO definitions must separate these cases before aggregating numbers.

## 10. Common misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "Any timeout means the server didn't process it." | A timeout only says the client lacked a result within its wait limit; the server may have executed side effects. |
| "Every 4xx code is a protocol error." | `403` is permissions, `409` can be business conflict, `429` is usage rate limits. |
| "Every 5xx code is a transport error." | `500`/`503`/`504` are usually valid HTTP responses reporting server/gateway errors. |
| "HTTP 200 guarantees business success." | `200` confirms HTTP processing succeeded per HTTP, while business outcome depends on contract; e.g., a status check may return `PENDING`. |
| "A business error means the API is malfunctioning." | Correctly rejecting due to low stock or invalid state can be exact, expected behavior. |
| "Just retry and it'll be fine." | Retrying non-idempotent writes can duplicate side effects; bad-request errors do not heal themselves. |
| "Sending `Idempotency-Key` is enough." | The server must publish and implement scope, retention, payload matching, and replay behavior. |
| "A 'Failed to fetch' error means the server is down." | Could be network, CORS, TLS, client abort, or other conditions; investigate further. |
| "The user-facing error code is enough to debug." | Request/correlation IDs and per-layer logs are needed, while protecting sensitive data. |

## 11. Case analysis exercises

Consider a fictional payment service accepting `POST /v1/payments` with amount, order ID, and deduplication key. The contract states: the same idempotency key and same content within 24 hours creates at most one transaction.

**Case A:** The client sends JSON missing a closing brace and receives `400 INVALID_JSON`. Which group is this? **Representation/contract syntax error at the protocol boundary**. Fix the body; identical retries will not help.

**Case B:** The client sends a valid request and receives `409 PAYMENT_ALREADY_SETTLED` because the order was already paid. Which group? **Business/state error**. Display or reconcile the existing status rather than creating a second payment.

**Case C:** The client sends the request, then encounters a read timeout. Can it conclude the account was not charged? **No.** The client does not know the outcome; use the deduplication key or query the transaction per contract.

**Case D:** The gateway returns `504 Gateway Timeout`. Is this "the client received no HTTP response"? **No.** The client received a valid HTTP response from the gateway, but the gateway did not receive the upstream result in time. Side effects still require reconciliation.

**Case E:** The server returns `200` with `amount` as a string, whereas the schema promises an integer. How is this classified? **Server-side representation contract violation**; do not silently alter data semantics by casting without an agreed rule.

**Case F:** The service rejects the request because the token lacks permission to pay for another account's order, returning `403`. Is this a JSON error or network expiration? **No.** It is an **authorization error**, expressed via HTTP.

A helpful question when investigating any API call is: **which layer did the request reach, did the caller get a reliable response, which preconditions were checked, and could the operation have created side effects?** The answers determine whether to fix input data, change business flow, inspect connectivity, retry safely, or resolve a server incident.

**Distinguishing transport, protocol, and business errors** is foundational to building APIs as inter-system contracts: messages must travel across the network, be parsed properly, and be evaluated under published rules. A reliable design must also address **uncertain outcomes from lost responses**, authentication and authorization, retry/idempotency mechanisms, operational limits, and compatibility obligations when contracts evolve.
