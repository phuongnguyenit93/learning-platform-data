# Calling External Services and Managing Network Dependencies

In a service-integration application, a single business operation often requires data or actions from other systems. For instance, when a customer places an order, the system may need to query an inventory service, fetch prices from a pricing service, calculate shipping fees, and ask a payment gateway to collect payment. HTTP is a common way for these systems to communicate; the **HTTP client** is the application-side component that actively constructs requests and receives responses.

The challenge does not end with sending a `GET` or `POST` request. Networks introduce latency and can fail intermittently; target systems may become overloaded, change their data contracts, or complete an operation without the caller ever receiving the response. Therefore, reliable HTTP client design must specify **what is being called, how long to wait, how to interpret outcomes, and how to behave when the outcome is uncertain**.

## 1. Where Does an HTTP Call Sit in a Business Flow?

Suppose `OrderService` processes a request to purchase a product:

```mermaid
sequenceDiagram
    participant U as Buyer
    participant O as OrderService
    participant I as Inventory API
    participant P as Pricing API
    participant G as Payment API
    U->>O: POST /orders
    O->>I: GET /stock?sku=ABC-123
    I-->>O: 200 + remaining stock
    O->>P: GET /prices/ABC-123
    P-->>O: 200 + unit price
    O->>G: POST /payments
    Note over O,G: Payment may have been processed<br/>but the response was lost on the network
    G--xO: Timeout / connection lost
    O-->>U: Unknown status; reconciliation required
```

The three HTTP requests in the diagram serve different purposes. Reading stock and price primarily retrieves data; the payment request has a **side effect**: transitioning state or recording a transaction. If no response arrives from the payment gateway, `OrderService` cannot infer that the transaction failed. Blindly resending `POST /payments` risks creating two charges.

Another system might use a different protocol or communication pattern, but when choosing an HTTP client, the development team must turn assumptions about the target service into explicit policies in code: contracts, deadlines, error classification, retry rules, and observability.

## 2. The Contract Between Caller and Target Service

An HTTP call involves more decisions than an endpoint name:

| Component | Questions to Answer | Example |
|---|---|---|
| Address and URI | Which host to call, which path, which parameters need encoding? | `https://inventory.example.com/v1/stock?sku=ABC-123` |
| Method | Read-only, replace, update, or create a transaction? | `GET` to query stock; `POST` to create a payment |
| Headers | Which content types are accepted, and how are trace identifiers passed? | `Accept: application/json`, `traceparent` |
| Authentication | How does the target service identify and authorize the caller? | Bearer token, mTLS, or request signing |
| Body | What schema, units, and validation rules apply to input data? | JSON containing `orderId`, `amount`, `currency` |
| HTTP status | What do success, not found, rate limiting, and server errors mean? | `200`, `404`, `429`, `503` |
| Response body | When is data present; which fields are required; are values valid? | `{"available": 8}` |

Example query request:

```http
GET /v1/stock?sku=ABC-123 HTTP/1.1
Host: inventory.example.com
Accept: application/json
Authorization: Bearer <access-token>
```

The response may be:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"ABC-123","available":8}
```

`200 OK` only indicates that the service replied at the HTTP level. The caller must still verify that the JSON matches the schema, whether `sku` matches the request, and whether `available` is a non-negative integer. Conversely, `204 No Content` succeeds without a body to parse. Never assume every `2xx` response contains JSON.

**The business contract does not map 1:1 to HTTP status codes.** `404` may mean the SKU does not exist and represent a normal lookup result, whereas `404` on a misconfigured endpoint indicates an integration error. `409 Conflict` may be a valid state conflict; `429 Too Many Requests` indicates the caller must reduce load or wait; `500`/`503` signals an issue on the target service side. Handling depends on the specific API definition.

In addition, URIs must be constructed by encoding each parameter according to its context. Do not directly concatenate user-supplied strings into paths or uncontrolled target URLs: doing so can corrupt parameters, direct requests to unintended hosts, or introduce SSRF vulnerabilities in services that accept URLs from input.

## 3. Why Are Network Dependencies Hard to Control?

### 3.1. Latency Is Part of the Outcome

A call can spend time on DNS resolution, TCP connection establishment, TLS handshake, waiting in a connection pool, sending the request, waiting for server processing, downloading the response, and decoding data. Even if a service typically responds in 50 ms, some requests can still be much slower due to network congestion or overload.

For sequential calls, total time grows roughly as the sum of each step; for independent steps that can run in parallel, duration depends on the slowest step plus coordination overhead:

```text
Sequential: 120 ms (stock) + 180 ms (price) + 250 ms (shipping fee) ≈ 550 ms
Parallel:   max(120, 180, 250) ms + coordination overhead           ≈ 250+ ms
```

Parallel execution is only suitable when calls are **truly independent** and the application enforces resource limits. Unbounded parallel calls increase connection counts and can trigger sudden load spikes on the target service.

### 3.2. Flow Availability Depends on Multiple Systems

If a flow requires four services to succeed *simultaneously*, each service has a 99.9% success probability, and failures are assumed independent, the probability that the entire flow succeeds is:

\[
0{,}999^4 \approx 0{,}996 \quad (99{,}6\%)
\]

This is an illustrative calculation, not an operational forecast: in reality, failures can be correlated because services share networks, infrastructure clusters, or providers. Still, it shows that every mandatory dependency increases the chance that the overall flow fails to complete.

### 3.3. State May Be Inconsistent at Read Time

Stock quantities just read may change before reservation; prices may update between two requests; partner services may use caches or asynchronous processing. Thus, an HTTP client returning accurate data does not guarantee consistency across the entire transaction. Systems need business mechanisms such as inventory reservation, version checks, payment reconciliation, or compensation workflows when multi-service operations cannot execute within a single transaction.

### 3.4. Failures Span Multiple Layers and Outcomes Are Sometimes Uncertain

| Symptom | What Is Known | What Is Uncertain / Handling Direction |
|---|---|---|
| DNS resolution failed | Connection to target has not been made | Check configuration, DNS, and whether the failure is transient |
| TCP or TLS error | Secure communication channel could not be established | Check routing, certificates, trust store; never disable TLS verification as a "fix" |
| Connect timeout | Connection could not be established within the limit | Use appropriate timeouts; classify as a connection error |
| Response timeout / mid-stream connection drop | Full response was not received | Request may have reached the server and been executed |
| `429` | Server rejected due to rate limiting | Honor `Retry-After` if valid; throttle request rate |
| `502`, `503`, `504` | Path or target service is experiencing trouble | May retry with bounds if the operation is safe |
| `200` with invalid JSON schema | Response arrived, but data is unusable | Classify as contract/data error; do not coerce into invalid defaults |
| `200` with business rejection | HTTP succeeded, business operation was declined | Read the error code in the body per the API contract |

Key takeaway: **a communication failure is insufficient proof that the server-side operation failed**. This is especially critical for `POST` requests that create orders, charge payments, send messages, or mutate state.

## 4. Setting Timeouts and Latency Budgets

If a client waits indefinitely, a slow dependency can hold threads, execution flows, or connections longer than the application's load capacity allows. Distinguish between:

- **Connect timeout**: maximum time allowed to establish a connection; does not cover the entire HTTP exchange.
- **Request/response timeout**: time limit for a single exchange according to the library's specific mechanism; verify carefully whether the library includes body-reading time.
- **Business deadline**: overall time budget for the entire flow, including queuing, individual calls, retries, and internal processing.

For example, suppose an order API has a response target of 1,500 ms. If data validation and saving the order take around 250 ms, the remaining budget for dependencies is only about 1,250 ms. Setting `request timeout = 3 seconds` for each dependency will not protect the overall target. The deadline must be allocated per step, and the **remaining** time must be checked before initiating a new call or retry.

Timeouts that are too low cause false failures under normal conditions; timeouts that are too high tie up resources and propagate outages. Choose values based on observed latency (especially high percentiles like p95/p99), caller capacity limits, and target service behavior. Do not apply one default number to every endpoint simply because they share a host.

## 5. Retries Must Be Tied to Operation Safety

Retries can rescue a request hit by a transient glitch, but they can also amplify load and trigger duplicate side effects.

| Scenario | Reasonable Starting Policy |
|---|---|
| `GET` lookup encountering transient connection error or `503` | May retry a few times if deadline remains and target service can tolerate it |
| `429` | Slow down call rate, honor `Retry-After` when present and within deadline |
| `400` due to invalid parameters | Fix the request; retrying as-is will not help |
| `401` due to expired token | Refresh credentials through the designed mechanism; do not loop indefinitely |
| `403` due to missing permissions | Fix access permissions; retrying as-is will not help |
| `POST` payment timed out | Status uncertain; reconcile using transaction ID or idempotency key before retrying |

In HTTP, `GET`, `HEAD`, `PUT`, and `DELETE` have idempotent semantics by specification: repeating an equivalent request is not intended to cause additional side effects beyond the first execution. Even so, a non-compliant API implementation can still cause side effects; `DELETE` can also return different status codes across calls. `POST` is not idempotent by default, though a payment API may support **`Idempotency-Key`** so the same transaction intent is processed once according to the provider's rules.

For transient errors, retries can use *exponential backoff* with *jitter* (a small random variance) to avoid many clients retrying at the exact same instant. For instance, two nominal waits of 100 ms and 200 ms are randomized and bounded by the overall deadline. With a 500 ms request timeout, three calls plus two waits can consume roughly `3 × 500 + 100 + 200 = 1,800 ms`, excluding other processing. If the gateway, service, and SDK each independently retry three times, lower-layer attempts can multiply to `3 × 3 × 3 = 27` in the worst case. Decide clearly **which layer owns retries**.

Do not treat retries as a cure-all: for authentication failures, invalid schemas, or a dependency under prolonged overload, retries only worsen the situation.

## 6. Keeping Errors at the Integration Boundary

An HTTP client should act as an **adapter** between external API contracts and internal domain language. Rather than letting every application layer inspect `statusCode` or catch connection exceptions, the adapter classifies outcomes into actionable meanings:

```text
Inventory API                         Business Layer
200 + valid JSON            ────────>  Stock information available
404 (SKU does not exist)    ────────>  Product not found
429 / 503 / timeout         ────────>  Inventory temporarily unavailable
200 + contract-violating JSON ──────>  Integration error requiring investigation
```

Do not silently turn a timeout into `available = 0`: users would see "out of stock" even though the system actually does not know whether inventory exists. Likewise, a payment call missing a response should be recorded as `PENDING` or `UNKNOWN` under the transaction model with an appropriate reconciliation path; never convert it to `FAILED` or `PAID` without evidence.

To limit failure propagation, depending on load and architecture, you can add:

- **Connection pooling / client reuse**: avoid creating new clients and connections per request, and configure appropriate connection limits.
- **Bulkhead / concurrency limits**: prevent thousands of requests waiting on one service from exhausting resources needed by other flows.
- **Circuit breaker**: temporarily stop calling a heavily failing dependency, then probe for recovery according to policy.
- **Rate limiting**: proactively keep traffic within the provider's contractual quota.
- **Business-meaningful fallback**: e.g., returning the most recent price marked with its timestamp and eligibility conditions; do not use stale data for chargeable amounts if doing so causes billing inaccuracies.

These mechanisms must be tuned per endpoint and operation criticality. For example, displaying product recommendations can tolerate missing auxiliary data, whereas payment collection typically demands strict control and reconciliation.

## 7. Minimal Example with JDK `HttpClient`

JDK 11 and later provide `java.net.http.HttpClient`. The example below uses Java 17, reuses the client, encodes query parameters, sends required headers, and sets two timeout types. It intentionally returns `HttpResponse` so the adapter layer can classify outcomes according to the API contract rather than assuming `send()` throws exceptions automatically on `4xx`/`5xx`.

```java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class InventoryHttpClient {
    // Reuse this instance for the lifetime of the application.
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public HttpResponse<String> getStock(String sku, String accessToken)
            throws IOException, InterruptedException {
        String encodedSku = URLEncoder.encode(sku, StandardCharsets.UTF_8);
        URI uri = URI.create(
                "https://inventory.example.com/v1/stock?sku=" + encodedSku);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + accessToken)
                .GET()
                .build();

        try {
            return client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw ex;
        }
    }
}
```

In production code, the adapter must also add: mapping status codes to business results/errors; checking `Content-Type` and parsing/validating the JSON schema; distinguishing `HttpTimeoutException` from other `IOException` errors when useful; tying timeouts to an **overall flow deadline**; applying bounded retries; and avoiding logging tokens. Token values must come from a secure credential issuance and refresh mechanism rather than being hardcoded.

`send()` is a synchronous call: the current thread blocks until a result arrives. The JDK also offers `sendAsync()`, returning a `CompletableFuture`. In the Spring ecosystem, `RestClient` fits synchronous calling styles, while `WebClient` supports reactive models and asynchronous flows. Choose based on application architecture and resource-management requirements; do not call `.block()` carelessly on an event-loop thread. Regardless of library choice, the questions around timeouts, contracts, retries, idempotency, authentication, and observability remain unchanged.

## 8. Security and Observability Are Part of Every Call

HTTP clients frequently carry sensitive data and serve as a primary point for diagnosing latency. At a minimum:

- Use HTTPS and verify certificates and hostnames; manage tokens/certificates through controlled secrets configuration.
- Send `Authorization` only to trusted destinations; be cautious with redirects and proxies. Restrict callable hosts/addresses if URLs originate from user input or external data.
- Record metrics by **target service, operation type, status group, latency, timeout count, and retry count**. Do not put raw URIs containing customer IDs or tokens into metric labels, as doing so explodes cardinality and leaks data.
- Propagate trace/correlation IDs according to system standards and conventions so a user request can be linked across multiple services.
- Emit structured logs containing target destination, method, status group, duration, attempt count, and normalized error code; mask tokens, cookies, personal data, and payment details.

A standalone `5xx` rate chart is insufficient: many requests may time out on the client side without ever receiving a server status. Measure communication errors, response errors, and authentication/data-contract errors separately. Additionally, a successful retry should still be recorded so a degrading dependency can be spotted before it becomes a user-visible outage.

## 9. Testing Under Abnormal Network Conditions

Running a single successful request does not prove a client is reliable. You can use a mock HTTP server such as WireMock, MockWebServer, or an internal test server to deliberately inject the following responses and delays:

| Scenario | What to Assert |
|---|---|
| `200` + valid JSON | Correctly parses and maps data, units, and required fields |
| `204` or unexpected empty body | Does not attempt to read body as if JSON were always present |
| `400`, `401`, `403`, `404` | Maps meaning accurately, does not retry indefinitely |
| `429` + `Retry-After` | Bounds attempts and stays within deadline; reduces request rate |
| `503` followed by `200` | Retries only when policy permits, applies backoff, and counts attempts |
| Server slower than timeout | Terminates cleanly and releases resources properly |
| Connection closed mid-body | Does not mistake an incomplete response for success |
| `200` + error JSON or missing fields | Detects contract violation; does not inject misleading defaults |
| Timeout after payment `POST` | Does not create duplicate transactions; uses idempotency key or reconciliation |
| High concurrent requests when upstream is slow | Enforces concurrency limits without exhausting all resources |

Not every scenario needs to be tested solely as a unit test. Unit tests fit mapping and retry policy verification; integration tests fit real HTTP behavior, TLS configuration, connection pooling, cancellation, and timeout enforcement. When testing retries, control clocks/schedulers or wait intervals to avoid flaky tests.

## 10. Design Case Study: Shipping Fee Calculation Service

An application needs to call `Shipping API` to quote shipping fees before a buyer confirms checkout. The screen's target response time is 1 second; the shipping service occasionally returns `503` and sometimes takes 2 seconds.

A design can start with these decisions:

1. **Determine mandatory vs. optional behavior:** if an exact shipping fee is unavailable, can the screen show "calculating fee" or must it block order confirmation? This governs the fallback strategy.
2. **Allocate the time budget:** reserve part of the 1-second budget for internal validation and rendering, and set the Shipping API timeout within the remaining budget; do not wait 2 seconds just because upstream is occasionally slow.
3. **Define retry rules:** since this is a read-only query that does not mutate state, it may retry once on transient errors if sufficient deadline remains; do not retry on an invalid shipping address (`400`).
4. **Limit load:** use a reused client, cap concurrent requests, and monitor `429` and `503` to avoid adding pressure when the partner is overloaded.
5. **Represent state accurately:** if the fee cannot be determined, return "quote unavailable" and allow recalculation per product rules; never treat a timeout as `0 VND`.
6. **Measure and test:** record latency, timeouts, and retry counts; test slow responses, malformed bodies, dropped connections, and concurrent load.

Changing context from "viewing a quote" to "confirming payment" shifts the policy: when side effects occur, deduplication keys, reconciliation, and unknown transaction states become top priorities. **No single HTTP client configuration fits every business operation.**

## Key Takeaways and Self-Check

Calling an external service is part of a distributed system: requests can fail, slow down, be rejected, or succeed without the response returning. Good HTTP client design begins with **the contract and business semantics**, then selects the library API. Before shipping an integration to production, ask yourself:

1. Which status codes/bodies represent valid business outcomes, and which are errors requiring handling?
2. If a request times out, are you certain the upstream did not execute the operation? If not, how will you reconcile?
3. What is the deadline for the entire flow, and how long is each dependency allowed to consume?
4. Which cases are safe to retry, up to how many attempts, and could they produce duplicate side effects?
5. If an upstream slows down or goes offline, how does the application protect its resources and present state to users?
6. Are logs, metrics, traces, and tests sufficient to distinguish network failures, HTTP errors, and data-contract violations?

Upcoming topics on URIs, headers, methods, responses, authentication, timeouts, retries, connection management, and JDK/Spring APIs will turn these decisions into operable, testable code.
