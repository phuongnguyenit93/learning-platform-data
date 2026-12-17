# Interceptors, Initializers, and ClientHttpRequestFactory

When an application uses **Spring RestClient** to call another service, `client.get().uri(...).retrieve().body(...)` only describes what is visible at the business layer. Underneath sit three frequently confused extension points: **`ClientHttpRequestInitializer`** prepares the request, **`ClientHttpRequestInterceptor`** intercepts the execution chain, and **`ClientHttpRequestFactory`** decides how requests are created and which HTTP transport is used. Understanding their boundaries helps place headers and authentication in the right spot, measure latency accurately, bound connections, configure timeouts, and avoid logging secrets or causing unintended side effects.

This lesson belongs to the **Spring RestClient** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. In line with designing reliable HTTP clients, we use these three components alongside URIs, methods, headers, responses, TLS, retries, observability, and network fault testing. Primary examples use Spring Framework **6.1+**, Java 17+; verify exact APIs if the project uses Spring 7 or a different request factory/transport.

## 1. Context: calling the Inventory API from the Ordering service

Suppose the application calls an inventory service to check remaining product stock:

~~~http
GET /api/stocks?sku=SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
X-Correlation-ID: order-682-trace-1
X-Client-Name: order-service
~~~

The server may return 200 with JSON, 401 when the token is invalid, 429 when rate-limited, 503 when overloaded, or drop the connection before sending a body. An operable integration must address four needs simultaneously:

- **Shared application headers**: client name, accepted content types, and non-sensitive metadata.
- **Per-call headers**: bearer tokens, correlation IDs, idempotency keys, and business context.
- **Call observability**: wait durations, HTTP codes, error groups, and traces/spans without logging tokens or private data.
- **Connection infrastructure**: DNS/TCP/TLS, proxies, connection reuse/pooling, connect/response timeouts, and security policies.

Putting all four concerns into a single interceptor makes code hard to reason about, can buffer large bodies in RAM, and can obscure connection wait times. A better design places each responsibility at the right layer.

## 2. Diagram: where do the three extension points sit?

~~~mermaid
flowchart TD
    A["Application calls RestClient GET/POST"] --> B["RestClient prepares method, URI, headers, and body"]
    B --> C["ClientHttpRequestFactory creates HTTP request"]
    C --> D["ClientHttpRequestInitializer customizes request"]
    D --> E["ClientHttpRequestInterceptor chain"]
    E --> F["HTTP transport executes I/O"]
    F --> G["Target service"]
    G --> F
    F --> E
    E --> H["RestClient handles status and HttpMessageConverter"]
    H --> I["DTO, ResponseEntity, or exception"]
~~~

This diagram is a **conceptual model**. Exact factory wrapping, request body writing, and initializer/interceptor invocation details depend on the implementation version; do not infer every callback observes identical request state at every moment. The takeaway is that **the factory provides the request/transport, the initializer customizes the request before use, and interceptors wrap execution**.

| Extension point | Spring interface | Common actions | What not to expect |
| --- | --- | --- | --- |
| **Initializer** | `ClientHttpRequestInitializer` | Set default headers, configure request attributes before use | Has no `ClientHttpResponse`, not a place for retries/status handling |
| **Interceptor** | `ClientHttpRequestInterceptor` | Add trace headers, measure/log metadata, alter or short-circuit requests, wrap execution chain | Not a pool/TLS manager; may force request body buffering |
| **Request factory** | `ClientHttpRequestFactory` | Create `ClientHttpRequest` backed by JDK/Apache/Jetty or chosen transport | Unaware of idempotency rules, business semantics, or JSON schemas |

`RestClient` **remains a synchronous API** even when choosing a request factory backed by an HTTP client with asynchronous I/O underneath. A `retrieve().body(...)` call still waits for the result on the calling thread. For an end-to-end reactive pipeline, consider `WebClient` and its matching connector; do not expect a factory alone to make `RestClient` non-blocking.

## 3. Distinguishing the Java contracts of the three interfaces

### 3.1. `ClientHttpRequestInitializer`

An initializer receives a `ClientHttpRequest`, mutates allowed fields, and **returns no response**:

~~~java
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.http.client.ClientHttpRequestInitializer;

ClientHttpRequestInitializer commonHeaders = request -> {
    request.getHeaders().set("X-Client-Name", "order-service");
    request.getHeaders().setAccept(List.of(MediaType.APPLICATION_JSON));
};
~~~

An initializer has **no** `byte[] body` or `ClientHttpRequestExecution` parameter. Thus it suits lightweight operations before request execution, especially when reading the full body is unnecessary. If headers vary per operation, clarify precedence; never silently overwrite caller-supplied `Authorization` or `Idempotency-Key`.

### 3.2. `ClientHttpRequestInterceptor`

An interceptor receives the request, the request body as `byte[]`, and an execution handle to continue the chain:

~~~java
import java.io.IOException;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class CorrelationInterceptor
        implements ClientHttpRequestInterceptor {

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution) throws IOException {

        // Do not generate a new ID if the business layer already set one.
        if (!request.getHeaders().containsKey("X-Correlation-ID")) {
            request.getHeaders().set("X-Correlation-ID", "generated-trace-id");
        }

        return execution.execute(request, body);
    }
}
~~~

`"generated-trace-id"` is only a placeholder illustrating the API; production code must pull the trace/correlation ID from the call's real context or a sufficiently unique generator rather than a constant. `execution.execute(request, body)` delegates to the next interceptor or transport. If omitted, the interceptor can **short-circuit** the call, but must return a response or raise an error conforming to the contract.

**Often overlooked:** this interface takes `byte[] body`. Enabling interceptors can force the HTTP pipeline to buffer the request body in memory rather than streaming it end-to-end, depending on the Spring version and request factory. For large file uploads, weigh resource impact carefully; an initializer is usually better when only setting headers.

### 3.3. `ClientHttpRequestFactory`

A factory supplies a request that can be written to and sent over a transport:

~~~java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.HttpMethod;
import org.springframework.http.client.ClientHttpRequest;
import org.springframework.http.client.ClientHttpRequestFactory;

// Core contract form of the interface:
// ClientHttpRequest createRequest(URI uri, HttpMethod method) throws IOException;
~~~

Normally, do not write a custom `ClientHttpRequestFactory` if JDK/Apache meets your needs. Use built-in implementations to configure connections, proxies, TLS, timeouts, and socket reuse. When writing a custom factory, take extra care with resource ownership, streaming, error handling, and interceptor compatibility.

## 4. Complete configuration with `RestClient.Builder`

The following example builds **one** shared `RestClient` for the Inventory API. It explicitly selects JDK HttpClient so transport behavior does not inadvertently shift if other dependencies appear on the classpath:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.http.client.ClientHttpRequestInitializer;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

public final class InventoryRestClientFactory {
    private InventoryRestClientFactory() {}

    public static RestClient create() {
        HttpClient jdkClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(jdkClient);
        factory.setReadTimeout(Duration.ofSeconds(3));

        ClientHttpRequestInitializer initializer = request -> {
            request.getHeaders().set("X-Client-Name", "order-service");
            request.getHeaders().setAccept(List.of(MediaType.APPLICATION_JSON));
        };

        ClientHttpRequestInterceptor interceptor =
                (request, body, execution) -> {
                    // Use route and method only; never log queries/tokens/bodies.
                    String method = request.getMethod().name();
                    String path = request.getURI().getPath();
                    long started = System.nanoTime();
                    try {
                        return execution.execute(request, body);
                    } finally {
                        long elapsedNanos = System.nanoTime() - started;
                        recordExchangeTime(method, path, elapsedNanos);
                    }
                };

        return RestClient.builder()
                .baseUrl("https://inventory.example")
                .requestFactory(factory)
                .requestInitializer(initializer)
                .requestInterceptor(interceptor)
                .build();
    }

    // Illustrative hook; replace with real metrics/observation API.
    private static void recordExchangeTime(
            String method, String path, long elapsedNanos) {
        // Record duration using route template; avoid raw user data in tags.
    }
}
~~~

The **1-second** and **3-second** timeouts are illustrative only, not fixed recommendations. `connectTimeout` configures the JDK for new connections; the JDK factory's `setReadTimeout` follows `HttpRequest.Builder.timeout(...)` semantics, not an overall business deadline. `RestClient` and its factory should be created in application configuration (e.g., as singleton beans) and reused, not re-created per call.

The example interceptor measures the execution duration of `execution.execute(...)`, which **does not automatically include the full time spent reading and decoding the response body**. With `retrieve().body(...)`, deserialization may occur after the interceptor returns `ClientHttpResponse`. To measure end-to-end SLA, place a timer at the gateway layer or use Spring's Micrometer Observation.

### 4.1. Calling the API with the configured client

~~~java
public record StockDto(String sku, int available) {}

public StockDto getStock(RestClient client, String sku, String accessToken) {
    StockDto stock = client.get()
            .uri(uriBuilder -> uriBuilder
                    .path("/api/stocks")
                    .queryParam("sku", sku)
                    .build())
            .header("Authorization", "Bearer " + accessToken)
            .retrieve()
            .body(StockDto.class);

    if (stock == null) {
        throw new IllegalStateException("Missing inventory response body");
    }
    if (stock.available() < 0) {
        throw new IllegalStateException("Invalid stock quantity");
    }
    return stock;
}
~~~

Here `StockDto` and `getStock` are usage examples in a Java class; `accessToken` must come from an auth source appropriate to the current request. Never store a mutable shared user token on a singleton `RestClient`. Validate inputs, keep URIs restricted to an allowlist or fixed base URL, and never let callers supply arbitrary external URLs.

## 5. What should an Initializer handle?

`ClientHttpRequestInitializer.initialize(request)` runs for each created request before it is used. It receives neither the response nor a body byte array, and can be used to:

- Set an **application-identifying** header such as `X-Client-Name`.
- Set `Accept` when all endpoints on the client expect JSON.
- Set lightweight metadata applying to every request, provided it does not overwrite caller-supplied specific data.
- Standardize request properties supported by the `ClientHttpRequest` interface.

### 5.1. Example preserving caller headers

~~~java
ClientHttpRequestInitializer initializer = request -> {
    if (!request.getHeaders().containsKey("X-Client-Name")) {
        request.getHeaders().set("X-Client-Name", "order-service");
    }
};
~~~

If callers set `X-Client-Name` for another purpose, decide per **contract and security policy** whether overrides are allowed. "Do not overwrite" is an illustrative choice, not a mandatory rule. For sensitive or high-trust headers, **forbidding overrides** from business layers and pinning the value at the boundary may be necessary.

### 5.2. When an initializer is unnecessary

If you only want simple default headers, `RestClient.Builder.defaultHeader(...)` or `defaultRequest(...)` can be more concise:

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example")
        .defaultHeader("X-Client-Name", "order-service")
        .build();
~~~

There is no need to write an initializer for every header. Choose an initializer when you need direct access to `ClientHttpRequest` during request preparation, or when sharing one initializer object between `RestTemplate` and `RestClient`.

**Do not depend on undocumented header precedence rules.** Headers can be modified at the request-spec, default-request, initializer, and interceptor layers. If multiple layers write the same header name, define a clear policy (for example, a dedicated auth layer is the sole writer of `Authorization`) and test the real ordering on your running Spring version.

## 6. Interceptors operate as a chain wrapping the request

`ClientHttpRequestInterceptor.intercept(request, body, execution)` provides **the prepared request, body bytes, and permission to invoke the next link**. Interceptors fit cross-cutting behavior across endpoints:

1. Injecting trace/correlation IDs into headers when authorized.
2. Measuring HTTP exchange time and logging **sanitized metadata**.
3. Adding or enforcing required headers before sending.
4. Wrapping responses or rejecting policy-violating requests.
5. Integrating circuit breakers/bulkheads at the proper scope, while managing errors and durations explicitly.

### 6.1. Interceptor order affects behavior

A builder can register multiple interceptors:

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example")
        .requestInterceptor(firstInterceptor)
        .requestInterceptor(secondInterceptor)
        .build();
~~~

`firstInterceptor` and `secondInterceptor` represent existing implementations. The builder appends each interceptor to the **end of the current list**. At runtime, outer interceptors enter first and receive the response as inner chains unwind:

~~~text
Application
   |
   v
FirstInterceptor: before execution
   |
   v
SecondInterceptor: before execution
   |
   v
HTTP transport
   |
   v
SecondInterceptor: after execution
   |
   v
FirstInterceptor: after execution
   |
   v
Application
~~~

If a timing interceptor sits before a header-mutating interceptor, metrics include both; if it sits after an interceptor that aborts sending the request, metrics may never be recorded. For tracing, auth, retries, circuit breaking, and logging, **ordering is part of the operational contract**.

When intentional reordering is required, the builder offers `requestInterceptors(Consumer<List<ClientHttpRequestInterceptor>>)` to manipulate the interceptor list, and similarly `requestInitializers(...)`. Do not mutate builder configuration concurrently after building and sharing a client. Write tests to verify ordering and resulting headers on the deployed Spring version.

### 6.2. Measuring HTTP status without leaking responses

`execution.execute(...)` returns a `ClientHttpResponse`. An interceptor is allowed to inspect status and headers to record metrics, yet **should not consume the body** if upper layers still need to deserialize JSON.

~~~java
import java.io.IOException;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class StatusObservationInterceptor
        implements ClientHttpRequestInterceptor {

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request, byte[] body,
            ClientHttpRequestExecution execution) throws IOException {

        long begin = System.nanoTime();
        ClientHttpResponse response = execution.execute(request, body);

        try {
            int statusCode = response.getStatusCode().value();
            long elapsedNanos = System.nanoTime() - begin;
            recordStatusAndLatency(
                    request.getMethod().name(),
                    request.getURI().getPath(),
                    statusCode,
                    elapsedNanos);
            return response;
        } catch (IOException | RuntimeException failure) {
            // Response was received, but interceptor failed to return it:
            // interceptor itself must close the response to prevent leaks.
            response.close();
            throw failure;
        }
    }

    private static void recordStatusAndLatency(
            String method, String path, int status, long nanos) {
        // Emit to real metrics system; never log tokens or bodies.
    }
}
~~~

An important point from the interceptor Javadoc: **if an interceptor receives a response and then throws an exception, it must close the response**. Conversely, after returning the response cleanly to `RestClient`, let `RestClient`'s body/response layer own the normal lifecycle. Avoid calling `response.close()` before `retrieve().body(StockDto.class)` finishes reading.

If `execution.execute(...)` throws `IOException` before returning a response, there is no response in hand to close. In that case, record an error metric via `catch`/`finally`, without mislabeling DNS/TLS errors as HTTP 500. If the metrics recorder itself throws an exception, it should not break a successful HTTP result; production code should use fault-tolerant, resource-bounded recorders.

### 6.3. When should you NOT use an interceptor?

| Responsibility | Why not stuff it into an interceptor | Better place |
| --- | --- | --- |
| Choosing proxy, TLS, mTLS, pooling | Belongs to transport configuration | `ClientHttpRequestFactory` or underlying HTTP engine |
| Turning JSON into `StockDto` | Interceptors are not message converters | `HttpMessageConverter` / `retrieve().body(...)` |
| Deciding whether a POST can be retried | Needs contract, idempotency, deadline, and business state | Gateway/resilience layer |
| Setting simple headers without reading body | Can add interception/buffering overhead | `defaultHeader` or initializer |
| Logging entire request/response bodies | Security risk, memory cost, breaks streaming | Structured logging with bounded/redacted content |
| Replacing HTTP errors with unchecked fake success | Distorts upstream contract semantics | Explicit fallback at business layer |

**Interceptors do not automatically make retries safe.** Calling `execution.execute(request, body)` repeatedly inside an interceptor is not a general-purpose retry contract: bodies may be non-replayable, executors can be stateful, previous responses must be closed, and POSTs may already have been processed. Implement retries at a calling layer with explicit attempt limits, backoff, deadlines, and idempotency.

## 7. `ClientHttpRequestFactory` chooses the HTTP engine and manages resources

`ClientHttpRequestFactory` is the boundary between the synchronous `RestClient` API and the actual HTTP transport library. Spring offers common implementations:

| Request factory | Underlying HTTP engine | When to consider |
| --- | --- | --- |
| `JdkClientHttpRequestFactory` | JDK `java.net.http.HttpClient` | Modern JDKs, shared client, configuring TLS/proxy/connect timeout via JDK |
| `HttpComponentsClientHttpRequestFactory` | Apache HttpClient 5 | Need pooling, connection/request timeouts, proxies, mTLS, and granular connection policies |
| `JettyClientHttpRequestFactory` | Jetty HTTP client | Projects already using Jetty or needing its transport policies |
| `ReactorNettyClientRequestFactory` | Reactor Netty HTTP client | Leveraging Reactor Netty transport in a matching stack, though `RestClient` remains synchronous |
| `SimpleClientHttpRequestFactory` | JDK `HttpURLConnection` | Simple environments; has transport/method and status-handling limitations |

If no request factory is specified, **Spring selects one based on classpath/runtime**: Apache or Jetty if present, then JDK `HttpClient` when the module is available, falling back to the simple default. Thus merely adding a dependency can silently change the active transport. For integrations sensitive to TLS, proxies, timeouts, or performance, configure the factory **explicitly** and test with the final dependency set.

### 7.1. JDK factory: well-suited for many JSON calls

The configuration example in section 4:

1. Created a `java.net.http.HttpClient` with a connect timeout and redirect policy.
2. Wrapped it in `JdkClientHttpRequestFactory`, setting a request read timeout per JDK factory semantics.
3. Supplied the factory to `RestClient.Builder.requestFactory(...)`.
4. Kept `RestClient` and the HTTP engine alive for the application lifecycle.

A `JdkClientHttpRequestFactory` instance reuses the passed-in JDK HTTP client. It does not spawn a new `HttpClient` on each `RestClient.get()`. Use separate factories for upstreams with differing TLS/proxy configurations and keep credentials isolated.

### 7.2. Apache HttpClient 5 factory: pooling and granular timeouts

When a connection pool with global and per-route quotas is required, Apache HttpClient 5 can be used. This example **illustrates Spring 6.1+/Apache HttpClient 5.x** and does not replace real load testing:

~~~java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

ConnectionConfig connections = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(1))
        .setSocketTimeout(Timeout.ofSeconds(3))
        .build();

PoolingHttpClientConnectionManager pool =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setDefaultConnectionConfig(connections)
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(500))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(pool)
        .setDefaultRequestConfig(requestConfig)
        .disableRedirectHandling()
        .build();

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apache);

RestClient inventoryClient = RestClient.builder()
        .baseUrl("https://inventory.example")
        .requestFactory(factory)
        .build();

// Manage apache/factory as shared resources and close on shutdown.
~~~

The limits of 80 total connections and 20 per route are illustrative only. Distinguish:

- `connectionRequestTimeout`: time **waiting to lease a connection from the pool**.
- `connectTimeout`: time **establishing a new connection**.
- `responseTimeout` or socket timeout: guards **response/I/O wait** phases per Apache client semantics.
- **End-to-end deadline**: must be managed by the application when covering business queues, retries, backoff, deserialization, and multiple calls.

Do not assume a 20-connection pool always equals 20 concurrent requests across every protocol. HTTP/2 can multiplex multiple streams if supported by transport/server; Apache Classic HTTP/1.1 configuration and behavior differ from Async HTTP/2.

**Resource ownership:** if `CloseableHttpClient` is shared, establish who closes it at application shutdown. Never create and close a client per call, or close a pool while another gateway still uses it. When using Spring-managed beans, choose proper destroy methods and avoid configuring multiple owners closing the same resource unpredictably.

### 7.3. Factories do not replace business logic

When a client gets `HTTP 429` or `503`, the factory cannot know whether a `POST /reservations` should be retried. When a response contains schema-invalid JSON, the factory cannot decide whether an empty list counts as success. Keep boundaries clean:

- **Factory/HTTP engine:** transport, connection pooling, proxies, TLS, and connect/read/write/response timeouts.
- **RestClient + message converters:** building requests, encoding bodies, reading status/headers/body.
- **Gateway/resilience layer:** validation, business error codes, retries, idempotency, admission control, deadlines, and fallbacks.

## 8. Designing headers: fixed, default, and per-transaction

Not every header belongs in an initializer or interceptor. A maintainable design typically categorizes them:

| Header | Lifecycle | Recommendation |
| --- | --- | --- |
| `Accept: application/json` | Same across most endpoints | `defaultHeader` or initializer; intentional override mechanism |
| `X-Client-Name` | Bound to application | Initializer or `defaultHeader` |
| `Authorization: Bearer ...` | Per caller/tenant/service token, may expire | Gateway/request-specific header, from properly scoped token provider |
| `X-Correlation-ID` / `traceparent` | Per request or trace | Propagate from tracing context via proper instrumentation; optionally via interceptor |
| `Idempotency-Key` | One side-effecting operation, kept constant across retries | Gateway responsible for generating and forwarding per attempt |
| `Content-Type` | Depends on outgoing body | Request `contentType(...)` or corresponding converter |
| `If-Match` / `If-None-Match` | Resource-level update/cache precondition | Supplied by business layer when needed |

### Headers attached with a body

Example JSON POST:

~~~java
record ReservationRequest(String orderId, String sku, int quantity) {}
record ReservationResult(String reservationId, String status) {}

ReservationResult result = client.post()
        .uri("/api/reservations")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .header("Authorization", "Bearer " + accessToken)
        .header("Idempotency-Key", idempotencyKey)
        .body(new ReservationRequest("682", "SKU-42", 1))
        .retrieve()
        .body(ReservationResult.class);
~~~

`client`, `accessToken`, and `idempotencyKey` are data available at the calling layer. `ReservationRequest` and `ReservationResult` are Java 17+ DTOs; the code illustrates request creation without null/business-status validation yet. **An idempotency key is meaningful only if the upstream commits to storing and honoring the key per contract**.

A globally registered interceptor attaching tokens must know how to fetch tokens per request; never read a mutable "current user token" from a singleton field. When relying on ThreadLocal/security context, consider calls running on executors, scheduled jobs, and context propagation; never assume a current user is always present.

## 9. How do status handlers, interceptors, and exceptions differ?

`RestClient` follows distinct steps upon receiving a response:

1. HTTP transport returns status, headers, and body, or throws an I/O error.
2. Outer interceptors can observe `ClientHttpResponse` and measure status/metadata.
3. The `retrieve()` layer applies default/custom status handlers. By default, 4xx/5xx errors typically become `RestClientResponseException` and subtypes.
4. If accepted as success, message converters read the body into a DTO.
5. The gateway validates the DTO and business rules.

### Handling 404 per endpoint contract

One endpoint may use 404 to indicate "SKU not found", while another treats 404 as a configuration failure. Do not register a shared status handler turning every 404 into an empty list.

~~~java
StockDto stock = client.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new StockNotFoundException(sku);
                })
        .body(StockDto.class);
~~~

`StockNotFoundException` is an application-defined exception. `onStatus` can be used at call scope, or `defaultStatusHandler` when the policy truly applies across all endpoints. Do not use an interceptor as the sole place mapping statuses to business errors if individual APIs have different contracts.

| Symptom | How does it pass through interceptors? | Upper layer's reaction |
| --- | --- | --- |
| HTTP 200 + valid JSON | Receives successful `ClientHttpResponse` | `body(StockDto.class)` produces DTO |
| HTTP 204 | Receives 204 response | Body may be `null`; handle per contract |
| HTTP 400/401/403 | Interceptors still see response | Default status handler may throw exception |
| HTTP 429/503 | Interceptors still see status | Bounded retry at gateway when safe |
| TCP reset/DNS/TLS | `execution.execute` may throw `IOException` | `RestClient` wraps/surfaces proper transport error |
| 200 with malformed JSON | Interceptors already observed HTTP 200 | Message converter throws parse error at a later layer |
| Interceptor throws after receiving response | Interceptor must close response | Gateway receives exception |

This is why a metric showing only "HTTP 200" **does not mean** the final request succeeded in business terms. Parse/validation outcomes, attempt counts, and deadlines must also be measured at the gateway.

## 10. How do timeouts, deadlines, pooling, and retries relate?

A call to Inventory passes through multiple stages:

~~~text
Business request arrives at application
   |
   +-- Wait for thread / admission permission (admission, bulkhead)
   +-- Wait to lease connection from pool (if transport uses one)
   +-- DNS, TCP, TLS
   +-- Send request headers/body
   +-- Wait for response headers/body
   +-- Decode JSON, validate DTO
   +-- Retry and backoff (if applicable)
   |
Return result or error
~~~

**Customizing interceptors does not automatically add an overall deadline.** A 1-second connect timeout only limits establishing a new connection; a response/read timeout may exclude time queued waiting for a connection; different request factories have distinct timeout semantics. If an SLA of 2 seconds is required, the gateway must manage the budget from request entry, covering all attempts and backoff.

Example:

| Stage | Duration |
| --- | ---: |
| Wait for inventory call quota | 200 ms |
| Wait for connection from pool | 500 ms |
| Connect/TLS | 300 ms |
| Server returns response | 1,500 ms |
| Decode and validate | 100 ms |
| **Total** | **2,600 ms** |

Even if every per-stage timeout is 2 seconds, the total 2-second SLA can still be breached. No "per-request timeout equals SLA" rule guarantees timely completion when admission waits or retries occur.

### Retries must create managed attempts

Do not call `execution.execute(request, body)` repeatedly inside an interceptor as a generic loop. Instead, the gateway/resilience layer should:

- Identify retryable errors: certain 429/502/503/504 responses and transient I/O errors.
- Separate idempotent GETs from state-creating POSTs; POSTs need upstream-supported `Idempotency-Key`s or status reconciliation.
- Cap total attempts, in-flight requests, backoff/jitter, and overall deadline.
- For each attempt, construct a request with valid headers/body while keeping the idempotency key constant for the same business operation.
- Respect valid `Retry-After` headers when time remains; avoid synchronized retries overloading the upstream.

**Timeout/cancellation does not prove the server failed to commit a POST.** For instance, the server may have reserved stock successfully yet the response was lost; blind retries can reserve stock twice. That is a business decision, not something a factory or interceptor configuration can infer.

## 11. Observability and security of interceptors

Good instrumentation answers: was latency in queuing, connect/TLS, upstream, decoding, or retries? Spring supports **Micrometer Observation** via `RestClient.Builder.observationRegistry(...)` with corresponding conventions when a registry is configured. This is usually the preferred starting point before writing a complex custom metrics interceptor.

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example")
        .observationRegistry(observationRegistry)
        .build();
~~~

The snippet assumes `observationRegistry` is a system-provided bean with Micrometer Observation on the classpath. It does not replace the request factory, timeout limits, or business-level metrics. When using automatic instrumentation, avoid emitting duplicate spans/metrics without clearly separating each one's purpose.

### Data to log vs data never to log

| Should log | Should NOT log |
| --- | --- |
| Dependency name like `inventory` | Bearer tokens, cookies, API keys |
| Method: GET/POST | Payment bodies / personal data |
| Route template: `/api/stocks/{sku}` | Full URLs with sensitive queries or individual SKUs as metric tags |
| Status / exception group | Raw `Authorization` or `Set-Cookie` headers |
| Exchange duration and total business duration | Private keys, cert passwords, proxy secrets |
| Attempt count and controlled trace ID | Stack traces containing secret request payloads |

### Risks of logging bodies in interceptors

Because interceptors receive `byte[] body`, logging raw bodies is both dangerous and costly in memory/CPU, especially for uploads or high request rates. Reading the response body inside an interceptor can also leave message converters **with no remaining data to read** unless buffering/wrapping is in place.

Spring provides `BufferingClientHttpRequestFactory` to support some body re-reading scenarios, yet enabling buffering is not a default choice for all endpoints: large responses or high concurrency can spike heap usage sharply. When diagnosing a specific request, cap logged bytes, redact sensitive fields, and use controlled sampling.

**Transport security** belongs to the factory/HTTP engine: always verify TLS certificates and hostnames, use only proxies/mTLS identities assigned to that upstream, and never disable certificate verification to work around environment issues. On redirects to another host, enforce policies preventing unintended credential forwarding. For externally supplied URLs, validate scheme/host/port to prevent SSRF.

## 12. Lifecycle management and thread-safe sharing

A built `RestClient` is designed to be shared across threads, much like a singleton gateway in a Spring application. Distinctions to maintain:

- **`RestClient.Builder`** is a configuration object; finish registering interceptors, initializers, factory, and converters **before** calling `build()`. Do not share one mutable builder concurrently across threads.
- **`RestClient`** is a shared API; each call constructs a new request with the URI, method, headers, and body of that transaction.
- **Request factory/HTTP engine** may hold connection pools, executors, and sockets; they should be long-lived and closed by container lifecycle policies on application shutdown.
- **Interceptors/initializers** may be shared across threads; avoid storing per-request state in mutable fields on shared instances.
- **Responses** must be read/closed per `RestClient` or `exchange(...)` callback contracts; when handling response streams directly, define ownership and cleanup clearly.

A simple Spring configuration pattern:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class InventoryHttpConfiguration {

    @Bean
    RestClient inventoryRestClient() {
        return InventoryRestClientFactory.create();
    }
}
~~~

`InventoryRestClientFactory` is the illustrative class from section 4. In real projects, inject base URLs, timeouts, proxies, TLS, and token providers from managed configuration rather than hardcoding domains or secrets; when multiple `RestClient` beans exist, use qualifiers to pick the proper upstream. For application-created transports/executors, register lifecycle management beans for those resources.

### `RestClient` is not `WebClient`

| Question | `RestClient` | `WebClient` |
| --- | --- | --- |
| Application API | Synchronous/fluent | Reactive/fluent |
| Caller blocks on `body(...)`? | Yes | `Mono`/`Flux` execute asynchronously upon subscription |
| Interceptors in examples | `ClientHttpRequestInterceptor` | `ExchangeFilterFunction` for WebClient |
| HTTP layer | `ClientHttpRequestFactory` | `ClientHttpConnector` |
| Is blocking on an event loop safe? | No | No |

Do not plug `ClientHttpRequestInterceptor` directly into `WebClient` as if they were the same extension point. The two APIs differ in filter mechanisms, threading, cancellation, and pooling.

## 13. Testing initializers and interceptors with MockRestServiceServer

`MockRestServiceServer` in `spring-test` binds to `RestClient.Builder`, verifying requests use the exact method, URI, and headers **without real network calls**. A crucial setup rule is **binding the mock server before calling `build()` on `RestClient`** so the mock request factory is injected into the builder under test.

### 13.1. Testing both extension points together

JUnit 5 example with Spring Framework 6.1+, `spring-test`, and a compatible Jackson converter on the classpath:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class InventoryRestClientTest {
    record StockDto(String sku, int available) {}

    @Test
    void appliesInitializerAndInterceptor() {
        AtomicInteger interceptCalls = new AtomicInteger();

        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example")
                .requestInitializer(request ->
                        request.getHeaders().set(
                                "X-Client-Name", "order-service"))
                .requestInterceptor((request, body, execution) -> {
                    interceptCalls.incrementAndGet();
                    request.getHeaders().set(
                            "X-Correlation-ID", "trace-test-1");
                    return execution.execute(request, body);
                });

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        server.expect(requestTo(
                        "https://inventory.example/api/stocks?sku=SKU-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("X-Client-Name", "order-service"))
                .andExpect(header("X-Correlation-ID", "trace-test-1"))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-42\",\"available\":7}",
                        MediaType.APPLICATION_JSON));

        RestClient client = builder.build();
        StockDto stock = client.get()
                .uri(uriBuilder -> uriBuilder
                        .path("/api/stocks")
                        .queryParam("sku", "SKU-42")
                        .build())
                .retrieve()
                .body(StockDto.class);

        assertNotNull(stock);
        assertEquals("SKU-42", stock.sku());
        assertEquals(7, stock.available());
        assertEquals(1, interceptCalls.get());
        server.verify();
    }
}
~~~

This test proves both the initializer and interceptor run when preparing requests, the body can be read via converters, and the interceptor runs once for one logical request. Because the request factory was replaced by a mock, **this test does not prove timeouts, pooling, TLS, or proxy behavior of the JDK/Apache engine**. Separate integration tests over real sockets are needed for those properties.

### 13.2. Testing interceptor order

When policies require a strict order, register two interceptors on the builder and track an event list:

~~~java
List<String> events = new java.util.concurrent.CopyOnWriteArrayList<>();

ClientHttpRequestInterceptor first = (request, body, next) -> {
    events.add("first-before");
    var response = next.execute(request, body);
    events.add("first-after");
    return response;
};

ClientHttpRequestInterceptor second = (request, body, next) -> {
    events.add("second-before");
    var response = next.execute(request, body);
    events.add("second-after");
    return response;
};

// Register first then second; run test against a successful mock server.
// Expected:
// first-before, second-before, second-after, first-after
~~~

This is an illustrative snippet; in a full test, attach them to the builder, set up server/response expectations, and assert `events`. If an inner interceptor throws an exception, the "after" lines written after `next.execute(...)` will not execute; to record metrics on error paths as well, use `try/finally` or appropriate `catch` handling. Especially when a response was already obtained yet cannot be returned, the interceptor must close it.

### 13.3. Behavioral test matrix

| Test case | Simulation | What must be proven |
| --- | --- | --- |
| Default headers | Standard GET | Initializer/`defaultHeader` set properly; no token leakage across callers |
| Per-request headers | Two callers with distinct correlation IDs | Interceptor propagates ID properly; no shared mutable fields |
| Two interceptors | Record before/after events | Chain wrapping order matches configuration |
| HTTP 200 | Valid JSON | Converter produces DTO; interceptor sees status |
| HTTP 204 | No body | Gateway handles null body per contract |
| HTTP 401/403 | Error status | No Authorization leaked in logs; error classified |
| HTTP 429/503 | Error status | Status handler and retry policy react properly, no infinite loops |
| HTTP 200 with malformed JSON | Parser throws error | HTTP metrics separated from business metrics; exception handled |
| Interceptor throws after receiving response | Intentionally fail recorder | Response is closed to prevent leaks |
| Large upload | Multi-MB body | Assess buffering impact when interceptors are enabled |
| DNS/TCP/TLS error | Socket-backed mock server, proxy, or TLS test | Factory/transport handles errors properly |
| Saturated connection pool | Small pool quota and high parallel load | Pool wait timeout and load limits enforce properly |
| POST lost response | Server commits then drops connection | Retries do not trigger duplicate side effects |
| Shutdown with in-flight calls | Stop gateway/HTTP engine | Clean shutdown per policy; shared pool not closed prematurely |

`MockRestServiceServer` fits the first part of the matrix: request construction, headers, converters, and status handling. For socket resets, mTLS, TLS handshakes, proxies, or real keep-alive, use a test server with real transport such as WireMock/MockWebServer and enforce test time bounds.

## 14. Common anti-patterns

| Anti-pattern | Why it causes bugs | Replacement |
| --- | --- | --- |
| Using an interceptor to pick proxy/TLS per request | Proxy/TLS belong to transport and cannot be safely swapped via headers | Configure separate factories/clients per transport policy |
| Creating `RestClient` inside every service method | Can multiply HTTP engines, pools, and resources | Instantiate singletons per upstream/policy |
| Logging bodies and all headers in interceptors | Leaks tokens, inflates memory, breaks streaming | Structured logging/redaction, bounded sampling |
| Reading `response.getBody()` in interceptor and returning original response | Subsequent converters find no body left to read | Avoid reading body; if required, use proper buffering/wrapping |
| Storing a `"currentToken"` on a singleton interceptor | Race conditions and cross-user authorization leaks | Fetch token from request context/properly scoped provider |
| Using an initializer for retries | Initializer lacks response/execution context | Retry at gateway with deadline/idempotency |
| Calling `execution.execute` in an infinite loop in interceptor | Uncontrolled resources, state, and body replayability | Bounded attempt policy outside interceptors |
| Skipping response close when interceptor throws | Leaks sockets/connections | `response.close()` on error path after receiving response |
| Assuming factory has a "3-second overall timeout" | Individual timeouts apply to distinct phases | End-to-end deadline + transport-layer timeouts |
| Increasing pool size without measuring upstream | Can trigger more upstream 429/503 errors | Admission control; measure latency and capacity |
| Relying on classpath-selected default factory | Transport can change silently when dependencies are added | Declare factory explicitly and test deployment |
| Treating HTTP 200 as business success | Body may violate schema or business rules | Validate DTO and track outcomes at gateway |

### Diagnosing operational symptoms

| Symptom | Check first | Remediation |
| --- | --- | --- |
| Some requests lack trace headers | Interceptor order, context propagation, header overrides | Test requests from multiple callers; use standard tracing instrumentation |
| Low CPU yet servlet threads exhausted | Thread dumps, upstream wait times | Limit in-flight calls and timeouts; consider non-blocking architecture if needed |
| High pending connections | Pool leased/available counts, upstream latency | Allocate quotas; check server capacity before enlarging pools |
| Tracing records two identical HTTP spans | Observation and custom interceptor both creating spans | Assign clear instrumentation ownership |
| 503 spikes after enabling retries | Retry counts, attempt concurrency, backoff | Reduce retries, add jitter, circuit breakers, admission control |
| Heap spikes after enabling body logging | Buffering, body size, concurrent calls | Disable/bound body logging, use streaming |
| Timeouts shift after adding a dependency | Classpath auto-selected a different factory | Choose an explicit request factory and re-test |
| An interceptor hides upstream errors | Improper short-circuiting/exception mapping | Only fall back per contract, preserving traces and causes |

## 15. Practical exercise: building an operable InventoryRestClient

**Requirements:** the Ordering application uses Spring `RestClient` to call two endpoints:

- `GET /api/stocks?sku=...`: reads stock, requires fast responses.
- `POST /api/reservations`: reserves inventory, has side effects, requires an upstream-supported idempotency key or reconciliation mechanism.

Execute in stages:

1. **Configuration design:** use `RestClient.Builder` with a fixed base URL and an explicitly chosen `ClientHttpRequestFactory`; document which engine owns connect/read/response/pool timeouts.
2. **Initializer:** set default `X-Client-Name` and `Accept`. Prove it does not clobber headers explicitly set on an endpoint.
3. **Interceptor:** inject proper trace/correlation IDs per transaction; measure metadata without reading raw response bodies or logging tokens/bodies.
4. **Interceptor chain:** register at least two interceptors and test entry/exit ordering.
5. **Gateway:** handle GET DTOs, POST responses, 204/null, malformed JSON, 400/401/403/429/503; never confuse data errors with transport errors.
6. **Timeouts and quotas:** cap in-flight calls to Inventory; enforce an overall deadline and reject early when overloaded.
7. **Retries:** retry only permitted transient errors; for POSTs, preserve the exact idempotency key across attempts if supported by the contract.
8. **Testing:** use `MockRestServiceServer.bindTo(RestClient.Builder)` to verify headers/order/statuses, then use a real test HTTP server to simulate socket resets, TLS, timeouts, and pool saturation.
9. **Observability:** compare HTTP transport time, deserialization time, and total business duration. Avoid double-counting if Micrometer Observation is already enabled.
10. **Shutdown:** identify who owns the HTTP engine, connection manager, and executors; ensure resources are not closed before in-flight requests finish/cancel.

Result recording template:

| Scenario | Factory | Initializer applied? | Interceptor applied? | HTTP status / error | p95 end-to-end | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| Successful GET | *(fill)* | *(verify)* | *(verify)* | *(measure)* | *(measure)* | *(fill)* |
| GET 503 then 200 | *(fill)* | *(verify)* | *(verify)* | *(measure)* | *(measure)* | *(fill)* |
| GET malformed JSON | *(fill)* | *(verify)* | *(verify)* | *(measure)* | *(measure)* | *(fill)* |
| POST lost response | *(fill)* | *(verify)* | *(verify)* | *(measure)* | *(measure)* | *(fill)* |
| Pool saturated | *(fill)* | *(verify)* | *(verify)* | *(measure)* | *(measure)* | *(fill)* |
| TLS handshake error | *(fill)* | *(verify)* | *(verify)* | *(measure)* | *(measure)* | *(fill)* |

**Completion criteria:** learners can identify which policy sits at the initializer/interceptor/factory/gateway; verify callback ordering with tests; demonstrate separation of HTTP errors and parse errors; leak no secrets; prevent duplicate POST retries; and pinpoint bottlenecks under slow networks.

## 16. Self-check questions

1. What does `ClientHttpRequestInitializer` receive, and why is it unsuitable for handling HTTP responses?
2. How does `ClientHttpRequestInterceptor` differ from an initializer regarding the `byte[] body` and `execution` parameters?
3. When should `defaultHeader` be used instead of writing an initializer?
4. Why can an interceptor logging the entire body cause memory spikes during large uploads?
5. If an interceptor receives a `ClientHttpResponse`, then metric recording fails and throws an exception, who must close the response?
6. What is the before/after execution order of two interceptors when both call `execution.execute(...)`?
7. Which `ClientHttpRequestFactory` uses JDK HttpClient and which uses Apache HttpClient 5?
8. Why can adding an HTTP client dependency alter `RestClient`'s transport if no factory is configured?
9. Can `connectionRequestTimeout`, `connectTimeout`, and `responseTimeout` be treated as a single timeout?
10. Why does a `RestClient` using the Reactor Netty request factory remain a synchronous API at the caller?
11. Why can an interceptor observe HTTP 200 yet the gateway still fail while parsing JSON?
12. Why can't retrying `POST /reservations` be decided solely from an HTTP status or `IOException`?
13. To test initializers and interceptors with `MockRestServiceServer`, must you bind to the builder before or after `build()`?
14. Can `MockRestServiceServer` prove real socket reuse and TLS certificate validation?
15. What data is safe to put in metric tags, and why are raw SKUs/tokens/queries unsuitable?
16. If two upstreams have different proxy/mTLS policies, should you share one client/factory or split by transport policy?

## 17. Official references

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): configuring `RestClient`, factories, interceptors, and initializers.
- [Spring Framework 6.1 — RestClient.Builder](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html): `requestInterceptor`, `requestInitializer`, `requestFactory`, `observationRegistry`.
- [Spring Framework — ClientHttpRequestInitializer](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/http/client/ClientHttpRequestInitializer.html): request initialization callback and differences from interceptors.
- [Spring Framework — ClientHttpRequestInterceptor](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/http/client/ClientHttpRequestInterceptor.html): request/body/execution parameters and responsibility to close responses on exception.
- [Spring Framework — JdkClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/http/client/JdkClientHttpRequestFactory.html): integrating JDK HttpClient and configuring read timeouts.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html): binding to `RestClient.Builder` and testing HTTP clients.

Examples focus on Spring Framework 6.1/6.2 APIs. When adopting Spring 7 or newer branches, verify changes in request factories, message converters, observability, and Apache/JDK HTTP engines. **Guiding principle:** initializers prepare requests, interceptors participate in the execution chain, and factories determine the transport; overall timeouts, idempotency, and business rules still belong at the gateway layer.
