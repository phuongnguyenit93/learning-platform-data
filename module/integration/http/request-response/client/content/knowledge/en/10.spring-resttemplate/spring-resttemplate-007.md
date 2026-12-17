# ClientHttpRequestInterceptor and Request Factory Configuration

## 1. The Problem to Solve

A Java application calls an Inventory service via Spring `RestTemplate`. Every request needs a correlation ID (`X-Request-ID`), an appropriate token, timeout configuration, a connection pool, and error logging. Repeating all this logic at every `getForObject()` or `exchange()` call site makes the codebase hard to maintain and prone to inconsistent behavior.

Spring separates these concerns into layers with distinct responsibilities:

- **`ClientHttpRequestInterceptor`:** intercepts outgoing requests before dispatch and observes or processes incoming responses upon receipt. Commonly used for correlation IDs, policy headers, logging/metrics, and certain authentication flows.
- **`ClientHttpRequestFactory`:** determines how concrete HTTP requests are created, which transport is used, and how timeouts and connections behave.
- **`ResponseErrorHandler`:** determines which statuses are errors and how HTTP errors are represented.
- **`HttpMessageConverter`:** converts between Java objects and request/response bodies.

Within the **Spring RestTemplate** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, this lesson focuses on **`ClientHttpRequestInterceptor` and request factory configuration**. It contributes to the broader goal of designing reliable HTTP clients for service integrations—from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and abnormal network testing.

After this lesson, you will be able to:

1. Diagram the `RestTemplate` execution lifecycle and locate interceptors, request factories, error handlers, and message converters.
2. Write reusable, thread-safe interceptors that neither exhaust response bodies nor leak tokens.
3. Choose between `SimpleClientHttpRequestFactory`, `JdkClientHttpRequestFactory`, and `HttpComponentsClientHttpRequestFactory` based on transport needs.
4. Configure timeouts, connection pools, and resource lifecycles for Apache HttpClient 5 when integrated with `RestTemplate`.
5. Distinguish HTTP errors from connection errors, and build tests for both interceptors and network transport.

> **Scope:** Examples use Spring Framework 6.x style, Java 17+, and Apache HttpClient 5.x for Apache snippets. Some configuration/constructor APIs depend on the Spring version; verify against your project's exact version before integrating. `RestTemplate` still appears in many existing applications; for new synchronous HTTP clients on supported Spring versions, Spring `RestClient` is a modern alternative.

## 2. Execution Lifecycle of RestTemplate

`RestTemplate` is a **synchronous** HTTP client: the calling thread generally blocks until response or error processing finishes. Interceptors do not make it asynchronous.

```mermaid
flowchart TD
    A["Business service calls RestTemplate"] --> B["Build URI, method, headers, and body"]
    B --> C["HttpMessageConverter writes request body"]
    C --> D["Interceptor 1"]
    D --> E["Interceptor 2"]
    E --> F["ClientHttpRequestFactory / transport"]
    F --> G["Proxy, network, and HTTP server"]
    G --> F
    F --> E
    E --> D
    D --> H["ResponseErrorHandler inspects status"]
    H --> I["HttpMessageConverter reads response body"]
    I --> J["DTO, ResponseEntity, or exception"]
```

This diagram outlines a typical request. Exact internal ordering of certain preparation steps depends on body handling, factory implementation, and version; **the core point** is that interceptors wrap `execution.execute(request, body)`, while the factory creates the transport-level request.

| Component | Question It Answers | What Not to Assign to It |
| --- | --- | --- |
| `RestTemplate` | API for GET/POST/PUT/DELETE and coordinating conversion/response handling | Directly managing low-level TCP socket details |
| `ClientHttpRequestInterceptor` | Before/after the HTTP call, what context should be added or measured? | Dynamically mutating pool/SSL configuration per request |
| `ClientHttpRequestFactory` | Which HTTP transport runs the request and how is it created? | Making business decisions like "out of stock" on status 404 |
| `ResponseErrorHandler` | Which statuses count as errors and how are they reported? | Replacing TLS verification or timeouts |
| `HttpMessageConverter` | How are Java objects encoded/decoded to/from media types? | Retrying requests or selecting backend hosts |

Easy-to-miss detail: **interceptors run before the error handler** on the normal response return path. Thus an interceptor can observe 4xx/5xx statuses without the status itself having thrown an exception yet. Conversely, an I/O failure from the transport causes `execution.execute(...)` to throw `IOException` before any `ClientHttpResponse` exists to inspect.

## 3. The ClientHttpRequestInterceptor Interface

The primary method signature is:

```java
ClientHttpResponse intercept(
        HttpRequest request,
        byte[] body,
        ClientHttpRequestExecution execution
) throws IOException;
```

Meaning of the three parameters:

- `request`: holds URI, method, and headers that the interceptor can read and—within supported limits—mutate headers.
- `body`: byte array of the request body passed through the interceptor chain. For large bodies, holding the request body as a byte array incurs **memory overhead**.
- `execution`: forwards execution to the next interceptor or down to the HTTP transport; call `execution.execute(request, body)` to run the rest of the pipeline.

A standard interceptor **calls `execute(...)` once** and returns `ClientHttpResponse` to the outer layer. It can adjust headers and measure elapsed time without altering the body content.

### 3.1. Ordering of Multiple Interceptors

With a list `[A, B, C]` where each interceptor calls `execution.execute` once:

```text
Outgoing request:  A -> B -> C -> HTTP transport
Incoming response: HTTP transport -> C -> B -> A
```

If interceptor B modifies `Authorization` after A, the HTTP transport receives a different value than A observed earlier. If C drains the response body, A or `RestTemplate` may have nothing left to read. Hence **interceptor order and responsibilities are part of the client contract**.

An interceptor can also **short-circuit** without calling `execute`, e.g., returning a stub response in tests. If intentionally calling `execute` multiple times to retry, evaluate body replayability, idempotency, tokens, deadlines, and closing each prior response; **never write ad-hoc retry loops** inside an interceptor.

## 4. Example Interceptor Attaching Correlation IDs and Timing

The Java example below ensures every request carries `X-Request-ID`. If the caller already supplied a valid ID, the interceptor leaves it intact; if absent, it generates a new one.

```java
import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class CorrelationInterceptor
        implements ClientHttpRequestInterceptor {

    private static final Logger LOG =
            LoggerFactory.getLogger(CorrelationInterceptor.class);

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution) throws IOException {

        if (!request.getHeaders().containsKey("X-Request-ID")) {
            request.getHeaders().set(
                    "X-Request-ID", UUID.randomUUID().toString());
        }

        long started = System.nanoTime();
        try {
            ClientHttpResponse response = execution.execute(request, body);
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
            LOG.info("HTTP method={}, status={}, elapsedMs={}",
                    request.getMethod(), response.getStatusCode().value(),
                    elapsedMs);
            return response; // Let RestTemplate consume/close the response.
        } catch (IOException error) {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
            LOG.warn("HTTP method={}, transportError={}, elapsedMs={}",
                    request.getMethod(),
                    error.getClass().getSimpleName(),
                    elapsedMs);
            throw error;
        }
    }
}
```

The example avoids logging full URIs, query strings, headers, or bodies because they may contain usernames, tokens, or sensitive data. In real applications, log a **normalized route name** (e.g., `/v1/stocks/{sku}`), upstream name, and trace ID from a validated context source.

**Limitations to understand:**

- Elapsed time inside the interceptor runs until `execution.execute` returns the response. It **does not necessarily include full response body decoding time** in `RestTemplate`. To measure end-to-end business latency, add metrics outside the call or via proper instrumentation.
- If the body is consumed after the interceptor returns, body read/parse failures occur downstream and do not pass through the `catch (IOException)` block shown here.
- Calling `getStatusCode()` normally does not consume the body; reading `response.getBody()` does and requires considering buffering.
- Generating an ID when context is missing is only illustrative. For distributed tracing, use a tracing framework's managed context and propagate valid IDs across services.

## 5. Installing Interceptors on a Shared RestTemplate

`RestTemplate` is configured once at startup and reused across calls. Example:

```java
import java.util.List;
import org.springframework.web.client.RestTemplate;

RestTemplate restTemplate = new RestTemplate();
restTemplate.setInterceptors(List.of(
        new CorrelationInterceptor()
));
```

When using multiple interceptors, **set the complete list at startup**. Never modify the interceptor list while multiple threads are issuing HTTP calls, and never store `HttpRequest` or user info in mutable fields on a singleton interceptor.

If a project already registers interceptors:

```java
restTemplate.getInterceptors().add(new CorrelationInterceptor());
```

Perform additions **during configuration before sending requests**. For Spring-managed beans, components registering interceptors should agree on ordering and avoid accidentally registering the same interceptor twice. Never rely on arbitrary bean ordering across customizers to determine which credential gets sent.

### 5.1. Designing Stateless Interceptors

An interceptor may serve hundreds of concurrent calls. Avoid:

```java
// BAD pattern: one request's token can overwrite another's.
private String lastUserToken;
```

Instead, pass tokens per request or use a provider fetching credentials from the call context. If credentials are read via `ThreadLocal`, ensure context propagates properly across executor/async boundaries; never assume context automatically follows onto arbitrary threads.

## 6. Authentication Interceptors: Fixed Service vs. Per-Request Values

Two common cases exist:

1. **Machine-to-machine:** an adapter calling an upstream using an application token, refreshed periodically.
2. **On-behalf-of-user:** the token or identity depends on the current call's user.

In both cases, **never freeze an expiring token** into a singleton at startup. A credential provider can fetch a valid token right before dispatching the request:

```java
import java.io.IOException;
import java.util.Objects;
import java.util.function.Supplier;

import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class BearerTokenInterceptor
        implements ClientHttpRequestInterceptor {

    private final Supplier<String> tokenSupplier;

    public BearerTokenInterceptor(Supplier<String> tokenSupplier) {
        this.tokenSupplier = Objects.requireNonNull(tokenSupplier);
    }

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request, byte[] body,
            ClientHttpRequestExecution execution) throws IOException {

        String token = tokenSupplier.get();
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("No valid Bearer token available");
        }

        request.getHeaders().setBearerAuth(token);
        return execution.execute(request, body);
    }
}
```

Here `Supplier` is an **illustrative contract**: real token providers must manage refresh, expiration, secret protection, and user scoping. For user tokens, retrieval must bind to the exact request context—never use a global variable mutated between requests.

**Do not attach tokens blindly to arbitrary URLs.** If a client permits arbitrary URLs or follows redirects to other hosts, the interceptor can leak Bearer tokens to unauthorized destinations. Restrict hostnames/schemes/targets, enforce redirect policies, and isolate clients across trust boundaries.

`Authorization` carries credentials for the target API; `Proxy-Authorization` carries credentials for a forward proxy. They serve different roles and are not interchangeable.

## 7. Response Lifecycle: Observe Without Losing the Body

A `ClientHttpResponse` holds more than status and headers—its body is an `InputStream` or lifecycle-bound source. When `RestTemplate` processes a response, converters typically need to read this stream **once** to instantiate a DTO.

Example interceptor that **does not consume the body**:

```java
@Override
public ClientHttpResponse intercept(
        HttpRequest request, byte[] body,
        ClientHttpRequestExecution execution) throws IOException {
    ClientHttpResponse response = execution.execute(request, body);
    int status = response.getStatusCode().value();
    // Record metric from status; never read response.getBody()
    // just to log payloads if downstream still needs the body.
    return response;
}
```

Common mistake in body-logging interceptors:

```java
// BAD pattern without buffering/rewind:
byte[] bytes = response.getBody().readAllBytes();
logDebug(bytes);
return response;
// Downstream message converters may find zero bytes left to read.
```

**Never call `response.close()` yourself before returning the response to `RestTemplate`**: doing so prevents converters from reading the body. If an interceptor **decides to handle the response itself** instead of forwarding it, it assumes responsibility for closing/releasing resources on that branch. On the normal execution path, `RestTemplate` closes the response once consumed.

## 8. BufferingClientHttpRequestFactory: When Multi-Read Bodies Are Truly Needed

Spring provides `BufferingClientHttpRequestFactory` to allow **re-reading response contents** when required via buffering. Illustrative example:

```java
import org.springframework.http.client.BufferingClientHttpRequestFactory;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

SimpleClientHttpRequestFactory transport =
        new SimpleClientHttpRequestFactory();

RestTemplate restTemplate = new RestTemplate(
        new BufferingClientHttpRequestFactory(transport));
restTemplate.getInterceptors().add(new CorrelationInterceptor());
```

This is **not** advice to enable buffering everywhere. Consider:

- Buffering increases **memory usage and data copying** when request or response bodies are large.
- Interceptors receive request bodies as `byte[]`, so intercepting uploads/streaming can negate streaming benefits or add memory pressure even without body logging.
- If payload logging is necessary, enforce **byte caps, truncation, and redaction**. Never log tokens, cookies, PII, payment data, or binary files.
- Exact class names and selective buffering options vary across Spring versions; verify against your project's API.
- Re-reading bodies does not make calls retry-safe: **request streams may be non-replayable**, and writes may already have run on the server.

In most systems, **logging status, duration, normalized endpoint, and trace ID** yields higher observability value at much lower risk than logging full request/response bodies.

## 9. What Problem Does Request Factory Solve?

`RestTemplate` is a high-level API; **`ClientHttpRequestFactory`** creates concrete request objects atop a specific transport. Therefore timeouts, proxies, pooling, TLS, redirects, and protocol quirks usually depend on the factory and underlying client.

| Common Factory | Underlying Transport | Best Suited When | What to Know |
| --- | --- | --- | --- |
| `SimpleClientHttpRequestFactory` | JDK `HttpURLConnection` | Simple examples, small apps, or matching JDK environments | Pooling, proxy, and timeouts follow JDK mechanics; lacks granular Apache manager controls |
| `JdkClientHttpRequestFactory` | `java.net.http.HttpClient` (Java 11+) | Leveraging JDK `HttpClient` and configuring transport on a shared client | Needs compatible Spring version; timeouts/redirects/proxies managed by JDK client & factory |
| `HttpComponentsClientHttpRequestFactory` | Apache HttpClient 5 on Spring 6.x | Needing pooling, route limits, proxy/TLS, and deep connection tuning | Must create and manage `CloseableHttpClient` & connection manager lifecycles properly |
| Custom factory | Organization's HTTP stack | Verified specialized requirements | Must honor `RestTemplate` contracts and resource cleanup |

**Choose the factory before tuning timeouts.** If your app uses `SimpleClientHttpRequestFactory` yet you tweak settings on an Apache client never wired into `RestTemplate`, those settings do nothing.

### 9.1. Configure the Factory Once

`RestTemplate` is designed for reuse after setup. Configure the request factory and interceptors **before exposing the bean to calling threads**. Do not swap the factory per request to achieve different timeouts: mutating shared config amid active calls causes unpredictable behavior.

## 10. SimpleClientHttpRequestFactory: Basic Example

When using the `HttpURLConnection`-backed factory:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(2_000); // milliseconds
factory.setReadTimeout(3_000);    // milliseconds

RestTemplate restTemplate = new RestTemplate(factory);
restTemplate.getInterceptors().add(new CorrelationInterceptor());
```

Notes:

- **Connect timeout** primarily bounds establishing the network connection; it is not total request time.
- **Read timeout** applies to waiting for data during reads; it does not guarantee a full response body finishes downloading in three seconds.
- These values use **milliseconds** via the factory's `int` API. Newer versions may offer `Duration` overloads.
- `HttpURLConnection` uses JDK keep-alive/reuse defaults; do not assume an Apache-style pool with `maxConnPerRoute`.
- If you need per-route caps, connection manager stats, and stale-connection recovery, use a dedicated transport rather than bolting arbitrary headers onto HTTP calls.

For HTTPS, **never disable certificate or hostname verification to "fix" TLS errors**. Configure truststores/certificates matching the target system.

## 11. Apache HttpClient 5: Factory for Connection Pools and Timeouts

High-load applications need connection reuse, connection caps, and pool saturation diagnostics. In Spring 6.x, `HttpComponentsClientHttpRequestFactory` uses **Apache HttpClient 5**. The example below targets **Apache HttpClient 5.2+ Classic** with compatible Java/Spring versions.

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.io.SocketConfig;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(2))
        .setSocketTimeout(Timeout.ofSeconds(4))
        .setTimeToLive(TimeValue.ofMinutes(5))
        .setValidateAfterInactivity(TimeValue.ofSeconds(10))
        .build();

SocketConfig socketConfig = SocketConfig.custom()
        .setSoTimeout(Timeout.ofSeconds(4))
        .setTcpNoDelay(true)
        .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .setRedirectsEnabled(false)
        .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .setDefaultSocketConfig(socketConfig)
                .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

RestTemplate restTemplate = new RestTemplate(factory);
restTemplate.setInterceptors(java.util.List.of(
        new CorrelationInterceptor()
));
```

In this example:

1. The **pool** caps connections at 100 total and 20 per route; this is not a requests-per-second rate limit.
2. **`ConnectionConfig.connectTimeout`** bounds establishing new connections, whereas **`RequestConfig.connectionRequestTimeout`** bounds waiting to **lease a connection from the pool**. These are separate phases.
3. **`RequestConfig.responseTimeout`** bounds waiting for a response in the Classic stack; it does not enforce an end-to-end business deadline. Socket timeout and response timeout can govern overlapping phases depending on transport behavior.
4. **`SocketConfig`** controls socket options like `SO_TIMEOUT`/TCP_NODELAY; it does not replace request-level timeouts.
5. `RestTemplate` is reused; **never allocate a fresh Apache client + manager for every HTTP request**.

### 11.1. Who Closes the Apache Client and Connection Manager?

Above, `apacheClient` and `manager` need **clear lifecycle ownership**. In a Spring app, expose them as beans so the container shuts them down cleanly, avoiding dangling sockets or threads after exit. **Never close `apacheClient` after each `restTemplate.exchange(...)`** while other calls share the pool.

Do not close `ClientHttpResponse` inside an interceptor that passes the response back to `RestTemplate`. Conversely, if using Apache client directly on raw responses, close responses via Apache's API to return connections to the pool.

### 11.2. Pool Exhaustion Timeouts Differ from Slow Upstreams

Suppose all 20 connections for a route are leased; the 21st request waits. It may fail with a **connection request timeout (pool lease)** before ever attempting TCP connect or sending bytes to the server. Increasing `responseTimeout` from three to ten seconds **will not fix** connection exhaustion.

When diagnosing, monitor **leased**, **available**, and **pending** connections alongside pool limits, and confirm every error path consumes/closes responses properly.

## 12. JdkClientHttpRequestFactory: Leveraging java.net.http.HttpClient

On supported Spring versions (e.g., Spring Framework 6.1+), `JdkClientHttpRequestFactory` can wrap a preconfigured `java.net.http.HttpClient`:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

HttpClient jdkClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkClient);

RestTemplate restTemplate = new RestTemplate(factory);
restTemplate.getInterceptors().add(new CorrelationInterceptor());
```

Do not assume JDK `HttpClient.Builder.connectTimeout` caps total duration of `RestTemplate.exchange`. Connection reuse, DNS, TLS, body reads, and request execution each have distinct characteristics. Spring's factory provides additional timeout options depending on version; configure explicitly and verify against an HTTP test server.

**Do not mix configurations from two stacks:** `PoolingHttpClientConnectionManager` belongs to Apache and does not manage JDK `HttpClient` connections. If the factory uses the JDK transport, tweaking Apache `RequestConfig` has zero effect.

## 13. How RestTemplate, Interceptors, and Error Handlers Cooperate

By default, `RestTemplate` uses `DefaultResponseErrorHandler`, treating HTTP **4xx/5xx** as errors and throwing appropriate exceptions. Thus:

```java
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.ResourceAccessException;

try {
    ResponseEntity<String> result = restTemplate.exchange(
            "https://inventory.example.com/v1/stocks/{sku}",
            HttpMethod.GET,
            null,
            String.class,
            "SKU-42");

    System.out.println("HTTP status: " + result.getStatusCode().value());
    System.out.println("Response body: " + result.getBody());
} catch (HttpStatusCodeException error) {
    System.out.println("Server/proxy returned HTTP status: "
            + error.getStatusCode().value());
    // Can inspect error.getResponseHeaders() and bounded body.
} catch (ResourceAccessException error) {
    System.out.println("I/O or transport access error: "
            + error.getClass().getSimpleName());
}
```

These catch branches are illustrative; production code must **classify exceptions and response data** per API contract. `HttpStatusCodeException` may not cover every subclass or failure mode across all versions, and `ResourceAccessException` can wrap varied causes. Never invent "HTTP 500" for a TCP failure where no server status arrived.

An interceptor can observe `response.getStatusCode()` before `DefaultResponseErrorHandler` turns 4xx/5xx into an exception. If the request fails during DNS/TLS, the interceptor catches an `IOException` (or related error) from `execution.execute(...)` with **no response**.

### 13.1. Customizing ResponseErrorHandler When Contract Requires It

Suppose an API defines `404` as "SKU does not exist" and business logic wants `Optional.empty()`. Two options exist:

- Keep the default error handler, catch the matching exception in the adapter, and map `404` to the business result;
- Customize `ResponseErrorHandler` deliberately, only if the team wants a different shared policy than the default.

**Never install an error handler that "ignores all 4xx/5xx" merely to avoid `catch` blocks.** Doing so lets converters try parsing error JSON into success DTOs, producing corrupted data or cryptic errors. Either way, preserve status, headers, and error body schemas for accurate handling.

## 14. Request Bodies, Content-Type, and Interceptor Overhead

Interceptors receive `byte[] body`, which is convenient for adding headers or signing requests, though note its cost for uploads or streaming:

- Small JSON requests can sit in memory for converters/interceptors to process.
- Large files may be ill-suited to interceptors requiring the full request body as a `byte[]`. Evaluate streaming modes, transport behavior, and interceptor compatibility per Spring version.
- If an interceptor signs requests based on the body, canonicalize the exact **wire bytes**, headers, and URI. Altering the body after signing invalidates signatures.
- Signatures or checksums do not replace checking `Content-Type`, body length, idempotency, and TLS verification.
- Never manually set a wrong `Content-Length` that disagrees with actual bytes or override transport-owned headers.

For a request:

```http
POST /v1/orders HTTP/1.1
Host: orders.example.com
Accept: application/json
Content-Type: application/json
X-Request-ID: req-12ab
Idempotency-Key: checkout-op-42

{"sku":"SKU-42","quantity":2}
```

`Accept` specifies the expected response format; `Content-Type` describes the request body. `Idempotency-Key` must identify **one logical write operation** when the server supports idempotency; never mint a fresh key on retries of the same operation.

## 15. Timeouts, Retries, and Responsibilities Between Interceptors and Transport

A sound configuration distinguishes:

| Symptom | Component to Inspect | Example |
| --- | --- | --- |
| Waiting for pool connection | Apache connection manager/`RequestConfig` | Pool exhausted, pending queue growing |
| Cannot establish TCP connection | Transport connect timeout, DNS, route, proxy | Firewall drop or upstream not listening |
| Slow server response | Response/read timeout, gateway timeout | No response bytes received within wait window |
| Returned `429` or `503` | HTTP status + `Retry-After` + contract | Gateway throttling or server unavailable |
| Status received but body read fails | Stream/decoder/resource lifecycle | Response truncated mid-stream |
| POST processed but client timed out | Idempotency/business reconciliation | Risk of sending duplicate transactions |

**Never write naive retries directly inside an interceptor:**

```java
// DANGEROUS pattern, do not use:
for (int attempt = 0; attempt < 3; attempt++) {
    response = execution.execute(request, body);
}
```

Why:

1. Each `execute` can resend a request that already triggered side effects.
2. Each prior response must be handled/closed cleanly per lifecycle before retrying.
3. Tokens, request IDs, idempotency keys, and body replayability have distinct rules.
4. Proxy/gateway/service-mesh retries may already exist, causing **retry amplification**.
5. Total duration requires a deadline and backoff, not just per-attempt connect/read timeouts.

For production retries, pick **the single layer owning retry policy**, allowed conditions, attempt cap, and total budget. If using an external retry library, place it at the service/adapter boundary where business context ensures safety.

## 16. Proxies, TLS, and Redirect Policies

The request factory/transport is where you configure:

- HTTP forward proxies and proxy authentication;
- DNS, TCP connect, and connection pools;
- TLS truststores, client certificates for mTLS, and hostname verification;
- Redirect policies and credential-forwarding rules;
- Idle connection eviction, TTLs, and stale validation where supported.

These policies **do not belong in interceptor header logic**. For instance, to route HTTPS through a proxy, configure the proxy on the HTTP stack; rewriting the URL to `http://proxy.example:3128` or adding `Proxy-Authorization` to target requests cannot replace proper transport proxy setup.

If a gateway returns `504 Gateway Timeout`, `RestTemplate` receives **an HTTP 504 response** (then handled by the error handler), even if the client's read timeout hasn't expired. If DNS or TLS fails prior to any response, **no HTTP status exists**. Observe every hop and separate gateway timeouts from local client timeouts.

Never disable TLS validation or hostname verification just to bypass configuration errors. Fix invalid certificates with proper trust material and matching hostnames.

## 17. Testing Interceptors with MockRestServiceServer

Spring provides `MockRestServiceServer` to inspect requests produced by `RestTemplate` and script responses handled by adapters, **without opening real network connections**. This works well for verifying headers, execution order, and response mapping.

Example test using JUnit 5, Spring Test, and an interceptor with a fixed ID for assertion:

```java
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import java.io.IOException;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpRequest;
import org.springframework.http.MediaType;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

class RestTemplateInterceptorTest {

    @Test
    void addsCorrelationIdAndReadsJson() {
        RestTemplate template = new RestTemplate();
        template.setInterceptors(List.of(new FixedIdInterceptor()));
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(template).build();

        server.expect(requestTo(
                        "https://inventory.example.com/v1/stocks/SKU-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("X-Request-ID", "req-test-1"))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-42\",\"available\":3}",
                        MediaType.APPLICATION_JSON));

        String body = template.getForObject(
                "https://inventory.example.com/v1/stocks/{sku}",
                String.class, "SKU-42");

        org.junit.jupiter.api.Assertions.assertTrue(
                body.contains("SKU-42"));
        server.verify();
    }

    static final class FixedIdInterceptor
            implements ClientHttpRequestInterceptor {
        @Override
        public ClientHttpResponse intercept(
                HttpRequest request, byte[] body,
                ClientHttpRequestExecution execution) throws IOException {
            request.getHeaders().set("X-Request-ID", "req-test-1");
            return execution.execute(request, body);
        }
    }
}
```

This test verifies the interceptor **adds the ID** and builds the expected HTTP request, yet **does not prove** Apache pools, TCP timeouts, or real SSL work. To test transport behavior, run a real socket-backed HTTP test server or test proxy/gateway.

### 17.1. Testing HTTP Errors Separately from Transport Errors

With the mock server, return `404`, `429`, or `503` responses to test the error handler/mapping. With a socket-backed test server, inject faults like TCP resets, slow responses, truncated bodies, or closed idle connections.

**Do not expect `MockRestServiceServer` to faithfully simulate TCP/TLS timeouts**: it mainly tests request/response logic inside `RestTemplate`, not the real connection manager.

## 18. End-to-End Test Matrix

| Scenario | Suitable Tool | Expectation |
| --- | --- | --- |
| Interceptor adds header | `MockRestServiceServer` | Exact `X-Request-ID`, no duplicate headers |
| Interceptor sets `Authorization` | Mock server + concurrent calls | Each request receives the token matching its context |
| Interceptor order A/B | Mock server + recorder | Outgoing runs A→B, incoming returns B→A |
| HTTP `404`/`503` | Mock response | Interceptor sees status, error handler maps per policy |
| Observing status only | Mock JSON response | Converter still reads body after interceptor |
| Body logging with buffering | Mock + bounded test body | Body intact; size limits and redaction enforced |
| Wrong/missing request factory | Bean configuration check | Confirms chosen transport is active, not configuring an unused client |
| Pool lease timeout | Slow test server + small Apache pool | Requests queue then time out waiting for pool lease |
| Connect timeout | Controlled network layer | Transport error surfaced, no fabricated HTTP status |
| Read timeout | Test server accepts request then stays silent | Fails during data wait, cleans up response |
| Truncated body | Test server disconnects mid-response | Body read error, no bogus success DTO returned |
| Stale keep-alive | Proxy/LB closes idle connection | Handles reset/reconnect per policy; no blind POST retry |
| `429 Retry-After` | Test server returns header | Honors backoff/attempt cap per contract |
| Redirect to another host | Test server issues redirect | Never leaks Bearer token to untrusted destination |
| POST commits then drops response | Test server writes state before closing socket | No duplicate transaction; supports idempotency/reconciliation |

In concurrency tests, use barriers/latches to coordinate in-flight calls instead of relying solely on `Thread.sleep`. Measure **actual backend request counts** alongside adapter return counts; client or proxy retries can make those numbers diverge.

## 19. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting `connectTimeout` and assuming total call is bounded | Body/response or multi-hop routing can drag on | Enforce total deadline and verify every phase |
| Configuring Apache manager while `RestTemplate` uses JDK factory | Configuration has no effect | Verify active factory/transport |
| Creating a new `RestTemplate`/Apache pool per request | Resource waste, no connection reuse | Initialize shared client/manager, manage shutdown |
| Interceptor storing user token in mutable field | Credential leakage across concurrent requests | Supply tokens per request context |
| Interceptor draining response body just to log | Downstream converter gets empty stream | Avoid reading body; if unavoidable, use bounded buffering |
| Interceptor closing response before returning | Downstream cannot read body | Preserve lifecycle; let `RestTemplate` close normal branch |
| Retrying by looping `execution.execute` | Duplicate side effects, leaked responses | Put retry policy at proper layer with idempotency |
| Treating all 4xx/5xx as `IOException` | Loses HTTP status and error body details | Use status/error handler and classify exceptions |
| Logging all headers/bodies | Exposes tokens, cookies, PII; spikes memory | Redact, cap bytes, log safe metadata |
| Modifying interceptor list at runtime | Inconsistent behavior across threads | Complete configuration before client serves traffic |

## 20. Implementation Checklist for an HTTP Adapter

1. **Client scope:** is `RestTemplate` scoped cleanly to one upstream/trust boundary?
2. **Transport:** was the right `ClientHttpRequestFactory` chosen for pooling, TLS, proxy, and protocol needs?
3. **Timeouts:** are connect timeout, pool lease timeout, read/response timeout, and business deadline separated?
4. **Interceptors:** does each interceptor have clear scope, fixed ordering, and no shared mutable user state?
5. **Credentials:** are tokens scoped to context and prevented from leaking across off-policy redirects?
6. **Requests:** are URIs properly encoded, methods/headers/bodies true to contract, and idempotency keys logically scoped?
7. **Responses:** do interceptors preserve bodies, and do error handlers preserve status, headers, and useful error details?
8. **Resources:** are responses/connections properly closed or reused without leaking pools on error paths?
9. **Retries:** is one layer designated owner of retries, total attempts, and deadlines, especially for writes?
10. **Observability & testing:** do logs/traces/metrics exclude sensitive data, and do both mock-level and network-level tests exist?

## 21. Summary

**`ClientHttpRequestInterceptor` and `ClientHttpRequestFactory` address two distinct layers.** Interceptors are ideal for attaching correlation IDs, enforcing policy headers, collecting metrics, and observing HTTP responses without breaking body lifecycles. The request factory determines the underlying HTTP transport and real connectivity behavior—using `SimpleClientHttpRequestFactory`, `JdkClientHttpRequestFactory`, or `HttpComponentsClientHttpRequestFactory` with Apache HttpClient 5.

A reliable `RestTemplate` is stably configured, reused across requests, manages timeouts and connection pools at the right layer, protects tokens, preserves response bodies, avoids blind write retries, and is verified by both mock tests and real network-fault tests. Separating **interceptor – request factory – error handler – message converter** makes troubleshooting connection, timeout, auth, and response issues accurate and safe.
