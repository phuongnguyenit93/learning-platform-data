# Handling 408, 429, 5xx and Retry-After hints in HTTP clients

An application calling a partner API may encounter **408 Request Timeout**, **429 Too Many Requests**, or **5xx Server Error** even when the request and input payload are completely valid. These do not form a uniform group of errors: **408** relates to how long the server waits for the request, **429** indicates a rate limit was exceeded, and **5xx** reflects that the server or an intermediary could not complete the request. Some responses include **Retry-After** advising the client to wait before sending the next request.

Within the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, this lesson in the **Responses and Errors** chapter focuses on designing reliable HTTP clients for service integration: **classifying statuses accurately, deciding whether to retry, understanding Retry-After, bounding time/resources, protecting write operations, and observing outcomes**. Examples use **JDK HttpClient**, **Spring RestClient**, and **Spring WebClient**, while connecting to timeouts, connection pools, and testing abnormal network conditions.

After this lesson, you should be able to:

- Distinguish **HTTP 408**, **HTTP 429**, and **HTTP 500/502/503/504** from client-side timeouts or connection failures with no HTTP response.
- Explain why **not every 5xx should be retried** and why the method and operation repeatability matter more than status alone.
- Parse **Retry-After** in both **delay-seconds** and **HTTP-date** forms, handle overly large or invalid values, and combine it with backoff and deadlines.
- Build a retry policy with **attempt limits, jitter, total duration budget, concurrency caps, and resource management**.
- Choose appropriate response and exception handling patterns for JDK HttpClient, Spring RestClient, and WebClient.
- Test consecutive error responses, network timeouts, retry storm risks, and idempotency of write operations.

## 1. HTTP status is part of the outcome; not every error has a status

An HTTP request can fail at multiple stages:

~~~mermaid
flowchart TD
    A["Application prepares HTTP request"] --> B["DNS / TCP / TLS / pool wait"]
    B -->|Failed| X["Transport error: may have no HTTP response"]
    B -->|Succeeded| C["Send request, wait for server"]
    C -->|Timeout / connection reset| X
    C -->|HTTP response received| D{"Status"}
    D -->|"2xx"| E["Process success body"]
    D -->|"408"| F["Server timed out waiting for request"]
    D -->|"429"| G["Request rate limited"]
    D -->|"5xx"| H["Server / gateway failed to complete request"]
    D -->|"Other 4xx"| I["Handle error per API contract"]
    F --> J["Evaluate retry policy"]
    G --> J
    H --> J
    X --> J
    J --> K{"Safe to retry and budget remaining?"}
    K -->|Yes| L["Wait per backoff / Retry-After then retry"]
    K -->|No| M["Return error or final result to caller"]
    L --> A
~~~

Important point: **HTTP 408 or 504 is a response received from an HTTP peer**. Conversely, DNS, TCP, TLS errors, connection resets, or **client-side request timeouts** can occur without receiving any status at all. When there is no response, the client typically has even **less information** about whether the server actually processed the request.

| Scenario | Who detects/returns the error? | HTTP response present? | Common causes |
| --- | --- | --- | --- |
| **408 Request Timeout** | Receiving server/gateway | Yes, status **408** | Server did not receive a complete request within the time it was prepared to wait. |
| **429 Too Many Requests** | Upstream/API gateway/rate limiter | Yes, status **429** | Quota, rate, or throttling policy exceeded per token, user, IP, or endpoint. |
| **500 Internal Server Error** | Server | Yes, status **500** | Unexpected or unclassified failure on the backend. |
| **502 Bad Gateway** | Gateway/proxy | Yes, status **502** | Gateway received an invalid response from upstream. |
| **503 Service Unavailable** | Server/gateway | Yes, status **503** | Service temporarily unable to handle requests, often due to overload or maintenance. |
| **504 Gateway Timeout** | Gateway/proxy | Yes, status **504** | Gateway did not receive a timely response from upstream. |
| **HttpTimeoutException / ReadTimeoutException** | HTTP client/transport | Usually no | Request or network I/O exceeded the client-configured timeout. |
| **ConnectException / SSLException / UnknownHostException** | Network stack/client | No usable response | Unable to establish connection, complete TLS handshake, or resolve DNS. |

Do not equate **the time a server returns HTTP 408** with **connect timeout**, **response timeout**, **read timeout**, and **overall deadline** inside the client. Each measures waiting at a different stage and affects retry safety differently.

## 2. Meanings of 408, 429, and individual 5xx codes

### 2.1. HTTP 408 Request Timeout

**408** means the server **did not receive a complete request message within the time that it was prepared to wait**. Per HTTP semantics, the client may repeat the request on a new connection if appropriate. The server may close the connection after the response to avoid waiting indefinitely for data from the old client.

Typical causes include slow uploads, poor networks, a peer failing to finish sending the body, or reverse-proxy timeouts. Do not interpret 408 simply as "the server's business processing took too long." Neither should you treat 408 as conclusive proof that **no business change occurred** in multi-proxy topologies or when request state is incomplete.

An idempotent **GET** can be considered for retry over a new connection. For **POST** creating an order or payment, check the business contract and idempotency key; if the client or connection dropped, do not assume the server discarded the entire request.

### 2.2. HTTP 429 Too Many Requests

**429** (RFC 6585) indicates the client has sent **too many requests in a given amount of time or quota scope**. Limits may be tracked per API key, tenant, IP, user, endpoint, or service-wide. The response may include **Retry-After**.

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 60

{"type":"https://api.example.com/problems/rate-limit",
 "title":"Rate limit exceeded"}
~~~

This response tells the client **not to retry immediately**. Retrying immediately at the same rate prolongs quota exhaustion, increases load, and harms other legitimate requests. `Retry-After` suggests when to try again; it **does not guarantee** the next attempt will succeed.

If 429 recurs frequently, address the **source of load**: client-side rate limiters, concurrency limits, request batching, caching, reduced polling, or negotiating higher quotas with the partner. Retrying is only an operation-level recovery tactic.

### 2.3. HTTP 500, 502, 503, and 504

| Status | Interpretation | Considered default handling |
| --- | --- | --- |
| **500 Internal Server Error** | Server encountered an unexpected error. | Could be transient, or a persistent bug/bad-data crash. Retry only within tight bounds if API contract and observability justify it. |
| **502 Bad Gateway** | Gateway/proxy received an invalid response from upstream. | Often a candidate for bounded retries on GET/idempotent operations after checking load and deadlines. |
| **503 Service Unavailable** | Temporarily unavailable due to overload or maintenance. | Honor **Retry-After** when present; apply backoff, prevent retry storms, and coordinate with a circuit breaker. |
| **504 Gateway Timeout** | Gateway waited too long for upstream. | Safe to retry reads; for writes, **it is unknown whether upstream committed**, so rely on idempotency. |
| **501 Not Implemented** | Server does not support the requested functionality. | Usually **do not** retry the identical request without changing how it is invoked. |
| **505 HTTP Version Not Supported** | Server does not support the requested HTTP protocol version. | Do not retry identically; adjust protocol/transport configuration if permitted by contract. |

You cannot pick a policy of **retrying all 5xx** solely from the leading digit of the status. Codes like **501** or **505** usually describe configuration or capability conditions that waiting a few hundred milliseconds will not resolve. Even **500** can be triggered deterministically by input data causing a repeatable bug, making retries futile.

### 2.4. 504 differs from client timeout and from 408

Suppose a client calls through a gateway:

~~~text
Client            Gateway                 Service
   | POST order      |                       |
   |---------------->| POST order            |
   |                 |---------------------->|
   |                 |  Waited too long      |
   |<--- 504 --------|                       |
   |                                         |
   |                    Service may still complete POST
~~~

**504** does not prove the service failed to create the order. Similarly, a client-side timeout or connection reset may simply mean **the client does not know the outcome**. When an operation has side effects, the application should query state using an **idempotency key / business key / request ID** or a reconciliation mechanism rather than unconditionally resending.

## 3. Retry decisions combine multiple conditions

Retry only when **all** of the following hold simultaneously:

1. **The error is likely transient** and the API policy permits retrying: e.g., 429, 503, or certain 502/504/408 cases.
2. **The operation can be safely repeated**: the method is idempotent by protocol and actual behavior, or the endpoint provides an explicit deduplication mechanism.
3. **The request body source is replayable** without altering data or losing bytes.
4. **Time budget remains** for both waiting and the next request.
5. **Attempt budget, concurrency, and rate-limit budgets remain**, and the system is not in a load-shedding state.
6. **The connection target remains trustworthy**, and credentials, headers, and URI have not drifted outside the contract.

~~~mermaid
flowchart TD
    A["Receive HTTP response / transport exception"] --> B{"Recoverable status or error?"}
    B -->|No| F["Return final result/error"]
    B -->|Yes| C{"Idempotent or deduplicated?"}
    C -->|No| F
    C -->|Yes| D{"Replayable body? Attempts left?"}
    D -->|No| F
    D -->|Yes| E["Compute backoff + Retry-After"]
    E --> G{"Deadline and capacity left?"}
    G -->|No| F
    G -->|Yes| H["Wait non-blockingly, send next attempt"]
~~~

**Retrying is not error handling that turns every failure into success.** Once attempts are exhausted or retries are disallowed, the client must **preserve the original cause** and return a meaningful error to the caller. Never swallow status, request ID, timeout type, or retry count.

## 4. Idempotency: a condition more important than status alone

An **idempotent** operation has the same intended effect on server state when executed multiple times as when executed once (which does not mean every response looks identical). Under HTTP semantics, **GET/HEAD/OPTIONS/TRACE** are safe methods; **PUT/DELETE** are idempotent yet still modify data; **POST/PATCH** are not guaranteed to be idempotent.

| Request | Usually auto-retried? | What to verify |
| --- | --- | --- |
| **GET /products/42** | Possibly, on transient errors with remaining budget. | Load limits, tokens, caching, deadline. |
| **HEAD /files/42** | Possibly. | Same principles as GET. |
| **PUT /settings/42** with fixed body | Possibly per HTTP semantics, but check actual API behavior. | Replayable body; version/concurrency control; external side effects beyond primary data. |
| **DELETE /items/42** | Possibly by idempotency, but do not assume for every integration. | Second response may be 404; verify contract and external effects. |
| **POST /orders** | Not automatically without a safety mechanism. | Risk of duplicate orders if the prior request was already processed. |
| **POST /payments** | Not automatically unless payment API idempotency is confirmed. | Idempotency key, validity TTL, unknown outcome states. |
| **PATCH /inventory/42** increment quantity by 1 | Usually no. | Each replay may add another 1 unit. |

Example order-creation request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-CUS7-20261211-001

{"customerId":"CUS-7","amount":100}
~~~

**Idempotency-Key** prevents duplicate processing only when **the upstream documents and properly implements this mechanism**. The client must send **the exact same key for every retry of the same logical operation**, and never reuse keys across independent orders. Adhere to key scoping, retention windows, body-hashing rules, duplicate response semantics, and state-lookup capabilities. Adding an unsupported header **does not make POST idempotent**.

Even for GET, avoid retrying if it triggers expensive backend queries or if the system is already overloaded. Being safe/idempotent is an **enabling condition**, not a license for unbounded retries.

## 5. Retry-After header: two valid formats

According to HTTP Semantics, **Retry-After** carries one of two value formats:

1. **delay-seconds**: a non-negative decimal integer indicating seconds to wait after receiving the response.
2. **HTTP-date**: a specific point in time in HTTP date format, commonly **IMF-fixdate** in **GMT**.

Delay-seconds example:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
~~~

HTTP-date example (date is illustrative for format only):

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: Tue, 15 Nov 1994 08:12:31 GMT
~~~

**Retry-After: 120** means wait **at least around 120 seconds**, not retry 120 times. For an HTTP-date, the client calculates the wait from the current time until the specified timestamp. An HTTP-date in the past corresponds to a zero wait, though applying a minimal backoff is still wise to avoid immediate bursts against a struggling server.

Common contexts for this header:

- **503 Service Unavailable**: server states expected unavailability duration.
- **429 Too Many Requests**: endpoint enforces rate limits and may indicate when to retry.
- **3xx Redirection**: HTTP also allows Retry-After to suggest waiting before following a redirect; this differs from error retries.

Do not assume **every 429/503 includes Retry-After**. Clients need a fallback backoff policy when the header is missing; if the header is syntactically invalid, log it safely and handle conservatively per application policy.

### 5.1. Comparing Retry-After with other rate-limit headers

Some APIs return additional quota headers such as **RateLimit-Limit**, **RateLimit-Remaining**, and **RateLimit-Reset** (or vendor-specific header names). **Do not treat these headers as equivalent to Retry-After**: their format and meaning vary—Reset may be an epoch timestamp, delta seconds, or follow a specific standard draft.

When a partner sends both Retry-After and quota-reset headers, follow their documented contract; never blindly treat any number as seconds to sleep. Decisions may also need to distinguish **per-tenant/token rate limits** from global system limits.

### 5.2. Clock skew, huge numbers, and invalid values

With HTTP-date, client and server clocks can drift. The response's HTTP **Date** header can help estimate clock offset when implementing adjustments, though transit time, missing values, and untrusted clocks require care. Once a wait duration is computed, use a **monotonic clock** to enforce execution deadlines.

Edge cases to consider:

| Header | Interpretation / policy |
| --- | --- |
| **Retry-After: 30** | Wait at least 30 seconds if deadline allows; otherwise abort retry or defer to another schedule. |
| **Retry-After: 0** | Server requires no extra wait; you may still apply a small backoff and load limit. |
| **Retry-After: -1** | Invalid delay-seconds. Do not treat as -1 second and retry immediately. |
| **Retry-After: 1.5** | Invalid for delay-seconds; do not arbitrarily coerce to 1.5 seconds. |
| **Retry-After: never** | Invalid. Classify as malformed header; fall back to policy or stop retrying. |
| **Retry-After: 9999999999999999999** | Huge value may cause numeric overflow. Never let overflow wrap to 0 and trigger an instant retry. |
| Past HTTP-date | Suggested delay is 0; may apply minimum backoff. |
| Far-future HTTP-date | Do not sleep for days inside a synchronous request; check deadline or move work to a controlled delayed queue. |
| Multiple conflicting Retry-After headers | Do not arbitrarily pick the smallest; reject auto-retry and report a protocol anomaly. |

## 6. Calculating wait duration: backoff, jitter, and Retry-After

**Exponential backoff** increases the wait between attempts to avoid piling on load. A typical policy:

~~~text
baseBackoff = 200 ms
cap         = 3 s
maxAttempts = 3   (1 initial + up to 2 retries)

Backoff ceiling by retry number:
retry 1: 200 ms
retry 2: 400 ms
retry 3: 800 ms
... capped at 3 s
~~~

**Jitter** adds randomness so multiple clients failing concurrently do not all retry at the exact same instant. With **full jitter**, pick a random wait between **0** and the backoff ceiling for that retry. In environments where zero-delay retries must be avoided, apply a **minimum wait floor**.

When a response includes a valid Retry-After and policy permits retrying, a clean combination is:

\[
\text{delay} = \max(\text{local backoff with jitter},\ \text{Retry-After delay})
\]

If **Retry-After** exceeds the remaining time of the logical request, **never shorten Retry-After just to retry earlier**. Stop retrying, return an appropriate 429/503 failure, or schedule a later retry at the job layer if business rules allow. The wait duration is a **hint on when to try**, not a promise that the server will have recovered.

Example:

| Retry | Local jitter/backoff | Retry-After | Decision |
| --- | --- | --- | --- |
| 1 | 150 ms | Absent | Wait 150 ms if deadline remains. |
| 1 | 150 ms | 2 s | Wait at least 2 s. |
| 2 | 350 ms | 0 s | Wait 350 ms to spread load. |
| 2 | 350 ms | 1 hour | If only 3 seconds remain in deadline, do not resend within current logical request. |

**Attempt limits** must work alongside an **overall deadline**. Three attempts at 5 seconds timeout each plus backoff can consume nearly 15 seconds or more. A caller with a 6-second deadline must budget per-attempt timeouts and stop when time expires. Limiting retry counts alone is not enough.

### 6.1. Retry storms and load amplification

If an overloaded service causes **100 clients** to each retry every request **3 times**, it can receive up to **300 requests** instead of 100, worsening the outage. Across deep microservice call chains, retries at multiple tiers multiply request volume even further.

Complementary safeguards:

- **Client-side rate limiting** or token buckets per upstream/API key.
- **Concurrency limits / bulkheads** to bound in-flight requests and queues.
- **Circuit breakers** to shed load when an upstream is failing broadly.
- **Retry budgets** as a percentage of traffic, preventing retries from starving new requests.
- **Caching/batching** for suitable read operations to avoid redundant calls for the same data.
- **Coordinated throttling** when multiple instances share one API key/quota; independent per-instance waits do not always solve shared quota exhaustion.

Never call **Thread.sleep** on a Reactor Netty event loop or latency-sensitive async threads. With WebClient, use non-blocking delay signals like **Mono.delay**; with synchronous clients, sleep only on threads designed for blocking while keeping waiting requests bounded.

## 7. Java: reading and validating Retry-After

JDK **HttpClient** returns an **HttpResponse** even for error HTTP statuses such as 408, 429, or 503. HTTP 4xx/5xx **do not automatically make HttpClient.send throw an exception**. You must check the status:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.com/v1/products/42"))
        .timeout(Duration.ofSeconds(4))
        .GET()
        .build();

HttpResponse<Void> response = client.send(
        request, HttpResponse.BodyHandlers.discarding());

int status = response.statusCode();
String retryAfter = response.headers()
        .firstValue("Retry-After")
        .orElse(null);

System.out.printf("status=%d, hasRetryAfter=%b%n",
        status, retryAfter != null);
~~~

**BodyHandlers.discarding()** is suitable when only status/headers are needed and you do not want to buffer error bodies in RAM. When structured error details are needed, read a **size-bounded body** and avoid logging sensitive information. The endpoint in the example is an illustrative address.

### 7.1. Parser for delay-seconds and HTTP-date

The example below accepts a Retry-After value and the response reception timestamp. It returns **Optional.empty()** for invalid headers; for far-future values, it returns a **large safe cap** so callers recognize they must **stop retrying within short-deadline requests**, rather than overflowing to zero.

~~~java
import java.math.BigInteger;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private static final Duration FAR_FUTURE = Duration.ofDays(365);

    private RetryAfterParser() {}

    public static Optional<Duration> parse(String raw, Instant now) {
        if (raw == null || raw.isBlank()) {
            return Optional.empty();
        }

        String value = raw.trim();

        // delay-seconds: accept non-negative decimal digits only.
        if (value.matches("[0-9]+")) {
            BigInteger seconds = new BigInteger(value);
            BigInteger maxSeconds =
                    BigInteger.valueOf(FAR_FUTURE.getSeconds());
            if (seconds.compareTo(maxSeconds) > 0) {
                return Optional.of(FAR_FUTURE);
            }
            return Optional.of(Duration.ofSeconds(seconds.longValueExact()));
        }

        // Support common HTTP-date format (IMF-fixdate).
        try {
            Instant target = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME).toInstant();
            if (!target.isAfter(now)) {
                return Optional.of(Duration.ZERO);
            }
            Duration wait = Duration.between(now, target);
            return Optional.of(wait.compareTo(FAR_FUTURE) > 0
                    ? FAR_FUTURE : wait);
        } catch (DateTimeParseException ex) {
            return Optional.empty();
        }
    }
}
~~~

This parser illustrates the two primary formats with overflow protection; it is **not a complete implementation of every historical HTTP-date variant** an HTTP recipient may encounter. In production, use a proven date parser library, handle duplicate headers, and integrate clock-skew policies. **FAR_FUTURE does not mean "wait up to 365 days and then retry"**; against practical deadlines of seconds or minutes, this large duration signals the caller to abandon retrying.

Verification examples:

~~~java
Instant now = Instant.parse("2026-12-11T02:00:00Z");

System.out.println(RetryAfterParser.parse("90", now));
// Optional[PT1M30S]

System.out.println(RetryAfterParser.parse(
        "Fri, 11 Dec 2026 02:01:00 GMT", now));
// Optional[PT1M]

System.out.println(RetryAfterParser.parse("-2", now));
// Optional.empty
~~~

### 7.2. A bounded GET retry loop in JDK HttpClient

The following example intentionally **retries only GET** and selected statuses: **408, 429, 502, 503, 504**. It does not retry **500** by default, does not replay bodies, and does not retry transport exceptions (which require their own policy). **maxAttempts = 3** is the total number of requests, including the initial attempt.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class BoundedGetGateway {
    private static final int MAX_ATTEMPTS = 3;
    private static final Duration TOTAL_DEADLINE = Duration.ofSeconds(8);

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public HttpResponse<String> get(URI target)
            throws IOException, InterruptedException {

        long deadline = System.nanoTime() + TOTAL_DEADLINE.toNanos();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new HttpTimeoutException("Overall HTTP deadline exceeded");
            }

            HttpRequest request = HttpRequest.newBuilder(target)
                    .timeout(Duration.ofNanos(remaining))
                    .GET()
                    .build();

            HttpResponse<String> response =
                    client.send(request, HttpResponse.BodyHandlers.ofString());

            int status = response.statusCode();
            if (!retryableStatus(status) || attempt == MAX_ATTEMPTS) {
                return response;
            }

            List<String> hints =
                    response.headers().allValues("Retry-After");
            if (hints.size() > 1) {
                return response; // Do not retry when hint is ambiguous.
            }

            // Full jitter with 200 ms cap after first attempt, 400 ms next.
            long ceilingMillis = 200L << (attempt - 1);
            Duration localBackoff = Duration.ofMillis(
                    ThreadLocalRandom.current()
                            .nextLong(ceilingMillis + 1));

            Duration hinted = hints.isEmpty()
                    ? Duration.ZERO
                    : RetryAfterParser.parse(hints.get(0), Instant.now())
                            .orElse(Duration.ZERO);

            Duration delay = hinted.compareTo(localBackoff) > 0
                    ? hinted : localBackoff;

            long available = deadline - System.nanoTime();
            if (available <= 0 || delay.toNanos() >= available) {
                return response; // Not enough time to wait and retry.
            }
            TimeUnit.NANOSECONDS.sleep(delay.toNanos());
        }
        throw new IllegalStateException("Unreachable");
    }

    private static boolean retryableStatus(int status) {
        return status == 408 || status == 429 || status == 502
                || status == 503 || status == 504;
    }
}
~~~

Here, **RetryAfterParser** is the class from the previous section. This code illustrates **status-based retry for a repeatable GET**; when budgets run out on an error status, it **returns the final HttpResponse** so the caller can classify and map the error. For production clients:

- When `Retry-After` **fails to parse**, this example falls back to local backoff; a stricter policy might choose **not to retry**. Log the sanitized header-parsing error category.
- **BodyHandlers.ofString()** buffers the entire response body in RAM; swap in an appropriate handler with body-size limits if the upstream is untrusted or payloads are large.
- Exceptions like **HttpTimeoutException**, **ConnectException**, or **IOException** currently **propagate immediately**; retrying those requires a dedicated branch based on idempotency and whether the request may have been sent. Do not assume every `IOException` is safe to retry.
- The example uses **Thread.sleep** indirectly via `TimeUnit` only on synchronous threads permitted to block. Never run this loop on a Reactor event loop.
- To harden for production, add rate-limit/circuit-breaker policies, handle non-standard HTTP-dates, respect cancelled/interrupted tasks, inject `Clock` and `Delay` for deterministic tests, observe every attempt, and ensure targets/redirects are validated per upstream policy.

## 8. Spring RestClient: separating response exceptions from transport exceptions

With **Spring RestClient**, calling **retrieve()** typically turns HTTP 4xx/5xx into an exception reflecting the status. In Spring, **RestClientResponseException** exposes status, headers, and the error body:

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

try {
    Product product = restClient.get()
            .uri("/v1/products/{id}", "42")
            .retrieve()
            .body(Product.class);
    use(product);
} catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    String retryAfter = ex.getResponseHeaders() == null
            ? null
            : ex.getResponseHeaders().getFirst("Retry-After");

    // Convert to integration error model; retry decisions belong
    // in a bounded policy aware of method and idempotency.
    throw mapUpstreamError(status, retryAfter, ex);
}
~~~

In this snippet, **Product**, **use**, and **mapUpstreamError** belong to application code and must be defined accordingly. The goal is showing how to extract **status and Retry-After**. Errors without a response—such as connection timeout/DNS/TLS—typically surface via Spring request/transport exceptions (e.g., **ResourceAccessException**) and require a **separate classification branch**; never coerce every exception into code 503.

Two important caveats:

1. **Do not retry by catching generic Exception** around every `RestClient` call. That could retry JSON decode errors, validation failures, 401/403, 400, or unrecoverable programming bugs.
2. Timeouts, pooling, and request-body replayability depend on the configured **ClientHttpRequestFactory**/transport. A higher-level retry interceptor must know which operation it is repeating and ensure prior response bodies were released.

If you need to inspect intermediate status/headers without **triggering `retrieve()`'s default status handling**, `RestClient` supports **exchange(...)**:

~~~java
record UpstreamStatus(int code, String retryAfter) {}

UpstreamStatus result = restClient.get()
        .uri("/v1/health")
        .exchange((request, response) -> new UpstreamStatus(
                response.getStatusCode().value(),
                response.getHeaders().getFirst("Retry-After")));
~~~

**exchange** gives direct response handling, but the gateway must properly consume/close the body if reading data. Never use **exchange** just to ignore error statuses and return 200 from your own API.

## 9. Spring WebClient: retrying without blocking the event loop

**Spring WebClient** uses **Mono/Flux**; with **retrieve()**, HTTP 4xx/5xx usually produces a **WebClientResponseException** containing status, headers, and response info. The key difference from `RestClient` is that **retry wait delays must be expressed as reactive signals**, never via **Thread.sleep** on the event loop.

Example handling status and extracting `Retry-After`:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .build();

Mono<String> result = webClient.get()
        .uri("/v1/products/{id}", "42")
        .retrieve()
        .bodyToMono(String.class)
        .onErrorMap(WebClientResponseException.class, ex -> {
            int status = ex.getStatusCode().value();
            String hint = ex.getHeaders().getFirst("Retry-After");
            return new UpstreamException(status, hint, ex);
        });
~~~

**UpstreamException** is an application-defined business exception; this snippet illustrates error classification, **not automatic retrying**. Calling **block()** on an inappropriate thread or putting **Thread.sleep** in callbacks can stall the event loop and ruin the pipeline's non-blocking behavior.

### 9.1. RetryWhen only on selected statuses

For an idempotent GET, you can use Reactor's **retryWhen**. The example below caps total calls at **3 attempts** and overall pipeline time at **8 seconds**; it inspects `Retry-After`, applies backoff, and delays via **Mono.delay**:

~~~java
import java.time.Duration;
import java.time.Instant;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Retry retryForGet = Retry.from(signals ->
        signals.concatMap(signal -> {
            Throwable error = signal.failure();
            if (signal.totalRetries() >= 2
                    || !(error instanceof WebClientResponseException ex)
                    || !retryableStatus(ex.getStatusCode().value())) {
                return Mono.error(error);
            }

            long ceilingMs = 200L << (int) signal.totalRetries();
            Duration local = Duration.ofMillis(ceilingMs);
            String raw = ex.getHeaders().getFirst("Retry-After");

            Duration hinted = RetryAfterParser
                    .parse(raw, Instant.now())
                    .orElse(Duration.ZERO);
            Duration delay = hinted.compareTo(local) > 0
                    ? hinted : local;

            // If hint is too long, propagate error so caller can schedule later.
            if (delay.compareTo(Duration.ofSeconds(5)) > 0) {
                return Mono.error(error);
            }
            return Mono.delay(delay);
        }));

Mono<String> response = webClient.get()
        .uri("/v1/products/{id}", "42")
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(retryForGet)
        .timeout(Duration.ofSeconds(8));
~~~

Here, **retryableStatus** is the classifier from Section 7, and **RetryAfterParser** is the helper from Section 7.1. **Mono.delay** emits after the delay without calling `Thread.sleep`. Because **retryWhen** re-subscribes, a standard WebClient request `Publisher` issues a fresh request on each attempt.

This is a **basic bounded example**, not a complete production template. For production readiness:

- Add **jitter** to the local delay calculation so multiple instances do not retry in lockstep.
- Enforce an **overall deadline** and per-upstream limits alongside concurrency/rate budgets; `.timeout(...)` after `retryWhen` here applies to the entire publisher chain.
- Explicitly handle **WebClientRequestException**/connection errors without a response if permitted by contract; **never** retry all exceptions by default.
- If error responses carry large bodies, configure codec limits and classify errors without unbounded buffering.
- For POST or streaming request bodies, verify replayability and idempotency; copying a GET example for writes is unsafe.
- Custom WebClient **onStatus** handlers may alter exception types; the retry policy must match the application's error model.

### 9.2. Why not simply write retryWhen(Retry.max(3))?

**Retry.max(3)** can retry **every error** in the pipeline—including 400, 401, JSON decode failures, timeouts with unknown commit status, or business failures—unless filtered. It also ignores **Retry-After**, imposes no concurrency limits, and makes no distinction between reads and writes.

Always include **error-type and status filtering**, max retry limits, backoff/jitter, deadlines, and observability. If the policy applies across multiple clients, encapsulate it in a tested **RetryPolicy** component instead of reinventing rules per endpoint.

## 10. Error headers and bodies: read enough to diagnose, bound for safety

An upstream may return:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
X-Request-Id: req-52f1

{"type":"https://api.example.com/problems/maintenance",
 "title":"Temporarily unavailable"}
~~~

The client may need **status**, **Retry-After**, **X-Request-Id**, and partial error details for diagnostics. Yet error bodies remain upstream-supplied data; do not:

- Log entire bodies if they might contain tokens, PII, or customer data.
- Trust that every 503 returns valid JSON; gateways can return HTML or plain text.
- Assume a response body is always present; some errors have none.
- Buffer error bodies unboundedly in RAM or pass raw upstream error messages straight to end users.
- Rely on server-supplied prose error messages instead of statuses and defined policies to decide retries.

Standardize an **error model** at the integration layer, for example:

~~~text
UpstreamCallFailure
  - upstreamService: "catalog"
  - method: "GET"
  - routeTemplate: "/v1/products/{id}"
  - status: 503 (or absent if no response)
  - failureKind: "http_503" | "connect_timeout" | "read_timeout" | ...
  - retryableByPolicy: true/false
  - retryAfter: Duration? (when validly parsed)
  - attempts: 2
  - elapsed: 1450 ms
  - upstreamRequestId: "...", if present
~~~

The crucial distinction is **having an HTTP response** versus **having no response**; this supports accurate handling of 408/429/5xx, retry decisions, and incident investigation.

## 11. Timeouts, pools, retries, and Retry-After share one budget

Suppose a caller allows up to **6 seconds** for a logical request:

~~~text
0.0 s   Attempt 1: GET   -> 503 after 0.8 s
0.8 s   Retry-After: 2
2.8 s   Attempt 2: GET   -> 200 after 1.0 s
3.8 s   Completed within 6 s deadline
~~~

However, if `Retry-After` is 60 seconds, you cannot both **honor the server's instruction** and complete a retry within a 6-second deadline. In that case:

1. Finish the logical request with an appropriate error/response state.
2. If the business workflow has a job mechanism and supports deferred execution, schedule a separate **deferred retry** with deduplication/idempotency.
3. Never leave a thread or HTTP request hanging for 60 seconds after the caller's deadline has expired.

A reliable HTTP client must define:

| Budget type | Role |
| --- | --- |
| **Connect timeout** | Bounds connection establishment; depending on the library, may not cover all of DNS. |
| **Response/read timeout** | Bounds intervals waiting for data; does not replace an overall deadline. |
| **Per-attempt timeout** | Maximum duration for a single request attempt. |
| **Overall deadline** | Covers multiple attempts, backoff delays, and caller-controlled steps. |
| **Max attempts** | Caps total requests generated by a single logical operation. |
| **Connection pool/concurrency limit** | Prevents retries from exhausting connections or queues. |
| **Retry budget/rate limit** | Caps aggregate retry traffic when multiple instances encounter errors. |

With HTTP/1.1 or HTTP/2, connection pools and concurrent stream limits can become bottlenecks. Retrying into an exhausted pool increases pre-request queue times, triggering even more timeouts and retries. Simply raising max connections or thread counts without controlling upstream rate limits can make matters worse.

## 12. Distinguishing retry, circuit breaker, and deferred retry

| Mechanism | Goal | When appropriate |
| --- | --- | --- |
| **Short in-request retry** | Recover immediately from brief glitches while caller still waits. | GET hitting 502, or 503 with a short Retry-After and sufficient deadline. |
| **Rate limiter** | Keep request rate within quota. | Frequent 429s per API key/tenant. |
| **Circuit breaker** | Temporarily shed load to an upstream with high error rates. | Prolonged 503/timeouts needing caller protection. |
| **Bulkhead/concurrency limit** | Prevent one upstream from consuming all resources. | Many requests hanging/timing out. |
| **Deferred retry via queue/job** | Retry beyond caller's timeframe with persisted state. | Long Retry-After, maintenance windows, async batch/sync jobs. |
| **Status reconciliation** | Check outcome of an operation that may have committed. | POST payment/order timeouts or 504 with unknown outcome. |

**Deferred retries** require durable storage of the request, next attempt time, attempt count, permanent-failure handling, dead-letter queues, and deduplication. Do not simply set an in-process timer and assume it will reliably run after an application restart.

**Circuit breakers** and **Retry-After** can work together but do not replace one another: Retry-After is a signal from a single response; a breaker acts on observed error rates over a window and throttles client-side load generation.

## 13. Testing 408, 429, 5xx, and Retry-After

Use **WireMock**, **MockWebServer**, or a stub server capable of controlling statuses, headers, response sequences, disconnects, and delays. For retries, tests must also assert **actual requests received** to catch unintended loops, not just check the final return value.

### 13.1. Behavior matrix

| Scenario | Expected outcome |
| --- | --- |
| **GET**: 503 then 200 | One retry within budget; caller gets 200; 2 attempts recorded. |
| **GET**: 429 + Retry-After: 2, then 200 | Next attempt not sent before minimum wait, if deadline allows. |
| **GET**: 429 + Retry-After: 600, deadline 5 s | Does not retry early; returns 429 or corresponding error. |
| **GET**: 429 without Retry-After | Uses local backoff + jitter, respects max attempts. |
| **GET**: 503 + valid HTTP-date | Computes wait accurately, accounting for clock skew. |
| **GET**: 503 + past HTTP-date | Does not wait negative time; still applies local backoff if policy requires. |
| **GET**: 503 + huge Retry-After number | No overflow; does not retry immediately on parse failure. |
| **GET**: consecutive 502, 503, 504 | Stops at max attempts/deadline; never sends infinitely. |
| **GET**: consecutive 500 | Under example default policy, does not retry unless explicitly enabled for good reason. |
| **GET**: 501 or 505 | Does not retry identical request. |
| **GET**: 408 + connection close | If retried, builds request safely; client can open a fresh connection. |
| **GET**: 400/401/403/404 | Does not retry because statuses are outside retry policy. |
| **POST /orders**: 504 after server committed | No duplicate orders; idempotency/reconciliation verified. |
| **POST** non-replayable body: 503 | Does not arbitrarily replay body. |
| Client connect/read timeout, no status | Classified as transport failure; does not fabricate 408/504. |
| 100 clients receive 429 simultaneously | Jitter/rate limiter dampens synchronized retry spike. |
| Request cancelled while waiting to retry | Cancels timer/subscription; does not send next attempt. |

### 13.2. Testing the Retry-After parser

For the parser in Section 7.1, use a fixed clock:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class RetryAfterParserTest {
    private static final Instant NOW =
            Instant.parse("2026-12-11T02:00:00Z");

    @Test
    void parsesDelaySeconds() {
        assertEquals(Duration.ofSeconds(90),
                RetryAfterParser.parse("90", NOW).orElseThrow());
    }

    @Test
    void parsesHttpDate() {
        assertEquals(Duration.ofSeconds(60),
                RetryAfterParser.parse(
                        "Fri, 11 Dec 2026 02:01:00 GMT", NOW).orElseThrow());
    }

    @Test
    void rejectsInvalidHint() {
        assertTrue(RetryAfterParser.parse("-5", NOW).isEmpty());
        assertTrue(RetryAfterParser.parse("1.5", NOW).isEmpty());
    }
}
~~~

These tests do not need real wall-clock waiting. For retry logic, inject a **Clock**, jitter source, and scheduler/delay abstraction to verify deterministically when the next attempt is scheduled. Reactor provides **virtual time** for testing reactive flows; avoid multi-second real sleeps in tests just to assert a delay.

### 13.3. Testing network failures and responses with no HTTP status

A stub server can:

1. Accept a TCP connection and **never send a response** until the request times out.
2. Close the connection mid-stream while reading the request body.
3. Return 200 headers then **truncate the body** before completion.
4. Return 504 from a simulated gateway while modeling the upstream continuing to process.
5. Return consecutive 429s from the same quota; assert total attempts and elapsed latency.

Tests must verify **which errors carry an HTTP status** and which are purely transport exceptions; never write mock logic assuming "timeout == 408" when the HTTP client never actually received 408.

For non-idempotent POSTs, assert the count of server-side side effects. If a response is lost after the server persisted data, the client must not create two orders or two payment transactions due to unguarded retries.

## 14. Observability and operations

In multi-upstream integrations, observe both the **logical request** and **each attempt**:

| Signal | Purpose |
| --- | --- |
| **Final status and per-attempt status** | Distinguish brief 429 spikes from prolonged 503s; measure recovery via retries. |
| **Attempt count / retry count** | Detect traffic amplification and unnecessary retries. |
| **Retry reason** | E.g., **http_429**, **http_503**, **connect_timeout**, **connection_reset**. |
| **Retry-After delay and applied wait** | Verify whether clients honor server hints. |
| **Overall latency and per-attempt latency** | Separate upstream time, pool wait, backoff, and serialization/deserialization. |
| **Deadline exceeded / retries exhausted** | Understand why the client gave up. |
| **Circuit breaker / rate limiter state** | Identify throttling sources and prevent retry storms. |
| **Upstream request ID / trace ID** | Correlate logs on both sides when outcomes are ambiguous. |

Metric labels should use **upstream name**, **method**, **route template**, and status group (408, 429, 5xx) rather than URLs containing dynamic IDs or token values. Never log **Authorization**, Cookies, API keys, sensitive bodies, or credential-bearing query strings. If logging raw **Retry-After** for diagnostics, cap its length and avoid writing untrusted headers directly into unescaped log sinks.

A useful dashboard shows 429 rate by upstream and **anonymized/grouped** API key, percentage of retried requests, average attempt count, P95/P99 latency **including retries**, requests aborted by deadline, and queue/pool health.

When 429s rise, inspect **load generation rate, quota allocation, and call scheduling** first. When 503s rise, check **upstream health and load shedding**. When 408/504s rise, inspect **network latency, inter-hop timeouts, body uploads, and slow endpoints**. Simply increasing retry counts usually masks symptoms while raising total load.

## 15. Case study: inventory sync and order creation

A retail application calls two partner endpoints:

~~~text
GET  /v1/stock/{sku}      -> read inventory
POST /v1/orders           -> create order
~~~

Over 15 minutes, the partner exhibits:

- **GET /v1/stock/SKU-7** occasionally returns **503 Retry-After: 2**, then succeeds.
- Another batch of GETs hits **429 Retry-After: 30** due to exceeding API-key quota.
- **POST /v1/orders** returns **504** even though the server may already have saved the order.

An appropriate design:

**For inventory GETs:** bound concurrency per upstream, allow retrying 502/503/504/408 under a read policy using backoff+jitter and honoring Retry-After. If a shared quota hits 429, reduce call frequency or coordinate rate limiting across instances. If 30 seconds exceeds the caller's deadline, return an unavailable result and schedule re-sync via a proper background job.

**For order creation POSTs:** send the same **idempotency key** for the same logical order when supported by the partner. On 504 or client timeout, prioritize querying status by order ID/key; do not resend POST unconditionally. Only perform bounded retries if the partner confirms idempotency and clear replay semantics.

**For both:** measure final status, attempts, wait durations, request IDs, deadlines, and body bytes; never confuse HTTP 504 with a client-side timeout, and never leak tokens/credentials to other hosts via automatic redirects. Configure timeouts and connection pools to match total concurrency.

## 16. Checklist for a reliable HTTP client

1. **Classify errors accurately:** was there a 408/429/5xx response, or no response due to DNS/TCP/TLS/client timeout?
2. **Retry only appropriate statuses:** do not auto-retry all 5xx; 501/505 are usually configuration/capability mismatches.
3. **Evaluate idempotency and body replay:** especially for POST, PATCH, payments/orders, and requests that may already have been processed.
4. **Parse Retry-After when present:** support delay-seconds and HTTP-date, guarding against overflow and duplicate/invalid headers.
5. **Respect wait times:** apply local backoff+jitter and never send earlier than Retry-After; stop if the deadline is exceeded.
6. **Cap max attempts and overall deadline:** retries belong to one logical operation and must not endlessly reset budgets.
7. **Protect resources:** rate limits, bulkheads/concurrency caps, pools, circuit breakers, and retry budgets.
8. **Never block the event loop:** use reactive schedulers/timers with WebClient, and bound blocking threads for RestClient/JDK.
9. **Preserve error semantics:** status, network error category, upstream request ID, attempt count, and elapsed time.
10. **Test both outcomes and call counts:** alternating statuses, far-future Retry-After, network failures, duplicate POSTs, and cancellation.

**Key takeaway:** **408** means the server did not receive the complete request in time; **429** signals rate limiting; **5xx** covers diverse causes and does not mean all are recoverable via retry. **Retry-After is a timing hint**, while deciding **whether to retry** requires examining idempotency, request state, resource limits, and deadlines. A reliable HTTP client prioritizes **avoiding extra side effects or overloading an unstable upstream** during network and service turbulence.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — 408, 5xx, Retry-After, and method idempotency.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585#section-4) — definition of 429 Too Many Requests.
- [RFC 9110 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.3) — delay-seconds and HTTP-date formats.
- [RFC 9110 — HTTP-date](https://www.rfc-editor.org/rfc/rfc9110#section-5.6.7) — HTTP date-time formats.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — response handling, timeouts, and sync/async APIs.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — status and exception handling in RestClient/WebClient.
- [Project Reactor — Handling Errors and Retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html) — `retryWhen`, backoff, and organizing reactive pipelines.
